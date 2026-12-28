# Lithos Build System
# Builds the Lithos live ISO using the archiso profile in iso/.
# Run as a regular user: mkarchiso uses an unprivileged user namespace when
# it is not run as root.

SHELL := /bin/bash

DISTRO_NAME := Lithos
VERSION := 0.2.0
ARCH := x86_64

# Package variant: minimal (default) or full
VARIANT ?= minimal

# Archiso profile directory
PROFILE_DIR ?= iso

# Work directory must have plenty of free disk space and must not be tmpfs.
WORK_DIR ?= /var/tmp/lithos-work
OUT_DIR ?= out

# Override for debugging, e.g. KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
KERNEL_PARAMS ?= quiet splash cow_spacesize=50%

# ISO selection for test/iso-info targets; can be overridden on the command line.
ISO ?= $(firstword $(wildcard $(OUT_DIR)/*.iso))

# QEMU configuration
QEMU ?= qemu-system-x86_64
QEMU_MEM ?= 4096
QEMU_SMP ?= 4
QEMU_VGA ?= std
QEMU_ACCEL := $(shell test -w /dev/kvm && echo kvm || echo tcg)
QEMU_CPU := $(if $(filter kvm,$(QEMU_ACCEL)),host,max)
QEMU_DISPLAY ?= $(shell if $(QEMU) -display help 2>&1 | grep -qw gtk; then echo gtk; elif $(QEMU) -display help 2>&1 | grep -qw sdl; then echo sdl; else echo none; fi)
QEMU_DISPLAY_ARGS := $(if $(filter none,$(QEMU_DISPLAY)),-display none -serial stdio,-display $(QEMU_DISPLAY))
QEMU_EXTRA ?=

# UEFI firmware (4 MiB OVMF images)
OVMF_CODE ?= /usr/share/edk2/x64/OVMF_CODE.4m.fd
OVMF_VARS ?= /usr/share/edk2/x64/OVMF_VARS.4m.fd
OVMF_VARS_RUN ?= $(WORK_DIR)/OVMF_VARS.4m.fd

ifneq ($(filter $(VARIANT),minimal full),$(VARIANT))
$(error VARIANT must be 'minimal' or 'full' (got '$(VARIANT)'))
endif

.PHONY: help check check-packages repo-build build iso-info test test-bios test-efi test-unit clean install-deps

help: ## Show this help message
	@echo "$(DISTRO_NAME) $(VERSION) build system"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'
	@echo ""
	@echo "Variables: VARIANT=minimal|full PROFILE_DIR=$(PROFILE_DIR) WORK_DIR=$(WORK_DIR) OUT_DIR=$(OUT_DIR)"
	@echo "           ISO=$(ISO)"

check: ## Run static checks (shell/Python/ruff/PKGBUILD/GRUB/QML/package lists/version sync)
	@set -euo pipefail; \
		echo "Checking shell syntax..."; \
		bash -n iso/profiledef.sh iso/airootfs/root/customize_airootfs.sh iso/airootfs/usr/local/bin/lithos-install setup.sh scripts/setup-host.sh scripts/repo-build.sh scripts/repo-publish-check.sh scripts/package-smoke.sh scripts/qemu-smoke.sh; \
		sh -n packages/lithos-branding/lithos-os-release packages/lithos-hooks/lithos-plymouth-theme packages/lithos-hooks/lithos-systemd-boot packages/lithos-keyring/lithos-keyring.install; \
		bash -n packages/lithos-plymouth-theme/lithos-plymouth-theme.mkinitcpio; \
		echo "Checking Python syntax and lithpkg mirror..."; \
		python3 -B -c 'import ast, pathlib; [ast.parse(pathlib.Path(p).read_text(), filename=p) for p in ("tools/lithpkg/lithpkg.py", "iso/airootfs/usr/local/bin/lithpkg")]'; \
		cmp tools/lithpkg/lithpkg.py iso/airootfs/usr/local/bin/lithpkg; \
		python3 tools/lithpkg/lithpkg.py --version; \
		echo "Checking Python lint and formatting..."; \
		if command -v ruff >/dev/null 2>&1; then \
			ruff check tools tests; \
			ruff format --check tools tests; \
		else \
			echo "ruff not found; skipping ruff checks"; \
		fi; \
		echo "Checking PKGBUILDs..."; \
		for pkgbuild in packages/*/PKGBUILD; do \
			[ -e "$$pkgbuild" ] || continue; \
			pkgdir=$${pkgbuild%/PKGBUILD}; \
			bash -n "$$pkgbuild"; \
			srcinfo_tmp=$$(mktemp); \
			if ! (cd "$$pkgdir" && makepkg --printsrcinfo) >"$$srcinfo_tmp"; then \
				rm -f "$$srcinfo_tmp"; \
				exit 1; \
			fi; \
			if [ ! -f "$$pkgdir/.SRCINFO" ] || ! cmp -s "$$srcinfo_tmp" "$$pkgdir/.SRCINFO"; then \
				rm -f "$$srcinfo_tmp"; \
				echo "Stale or missing $$pkgdir/.SRCINFO; regenerate it with scripts/repo-build.sh --local --srcinfo" >&2; \
				exit 1; \
			fi; \
			rm -f "$$srcinfo_tmp"; \
			if command -v namcap >/dev/null 2>&1; then \
				(cd "$$pkgdir" && namcap PKGBUILD); \
			else \
				echo "namcap not found; skipping namcap on $$pkgbuild"; \
			fi; \
		done; \
		echo "Checking distro version sync..."; \
		iso_version=$$(sed -n 's/^iso_version="\([^"]*\)"$$/\1/p' iso/profiledef.sh); \
		os_version=$$(sed -n 's/^VERSION_ID="\([^"]*\)"$$/\1/p' packages/lithos-branding/os-release); \
		live_os_version=$$(sed -n 's/^IMAGE_VERSION=\(.*\)$$/\1/p' iso/airootfs/root/customize_airootfs.sh); \
		live_pretty_version=$$(sed -n 's/^PRETTY_NAME="Lithos Linux \([^"]*\)"$$/\1/p' iso/airootfs/root/customize_airootfs.sh); \
		live_sddm_subtitle_version=$$(sed -n 's/^subtitle=.*v\([0-9][0-9.]*\)$$/\1/p' iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user); \
		branding_version=$$(python3 -c 'import json; print(json.load(open("packages/lithos-branding/branding.json"))["version"])'); \
		branding_pkgver=$$(sed -n 's/^pkgver=//p' packages/lithos-branding/PKGBUILD); \
		if [ "$$iso_version" != "$(VERSION)" ] || [ "$$os_version" != "$(VERSION)" ] || [ "$$live_os_version" != "$(VERSION)" ] || [ "$$live_pretty_version" != "$(VERSION)" ] || [ "$$live_sddm_subtitle_version" != "$(VERSION)" ] || [ "$$branding_version" != "$(VERSION)" ] || [ "$$branding_pkgver" != "$(VERSION)" ]; then \
			echo "Version mismatch: Makefile=$(VERSION) iso/profiledef.sh=$$iso_version os-release=$$os_version live IMAGE_VERSION=$$live_os_version live PRETTY_NAME=$$live_pretty_version live SDDM subtitle=$$live_sddm_subtitle_version branding.json=$$branding_version lithos-branding/PKGBUILD=$$branding_pkgver" >&2; \
			exit 1; \
		fi; \
		if command -v grub-script-check >/dev/null 2>&1; then \
			echo "Checking GRUB configuration syntax..."; \
			grub-script-check iso/grub/grub.cfg; \
			grub-script-check iso/grub/loopback.cfg; \
		else \
			echo "grub-script-check not found; skipping GRUB syntax check"; \
		fi; \
		if command -v qmllint >/dev/null 2>&1; then \
			echo "Checking SDDM QML syntax..."; \
			qmllint iso/airootfs/usr/share/sddm/themes/lithos/Main.qml; \
		else \
			echo "qmllint not found; skipping QML syntax check"; \
		fi; \
		echo "Checking package lists for duplicates..."; \
		for list in iso/packages.x86_64.minimal iso/packages.x86_64; do \
			dups=$$(sed -e 's/#.*//' -e 's/[[:space:]]//g' -e '/^$$/d' "$$list" | sort | uniq -d); \
			if [ -n "$$dups" ]; then \
				echo "Duplicate packages in $$list: $$dups" >&2; \
				exit 1; \
			fi; \
		done; \
		if command -v shellcheck >/dev/null 2>&1; then \
			echo "Running shellcheck..."; \
			shellcheck -S warning setup.sh scripts/setup-host.sh scripts/repo-build.sh scripts/repo-publish-check.sh scripts/package-smoke.sh scripts/qemu-smoke.sh iso/profiledef.sh iso/airootfs/root/customize_airootfs.sh iso/airootfs/usr/local/bin/lithos-install packages/lithos-branding/lithos-os-release packages/lithos-hooks/lithos-plymouth-theme packages/lithos-hooks/lithos-systemd-boot packages/lithos-plymouth-theme/lithos-plymouth-theme.mkinitcpio packages/lithos-keyring/lithos-keyring.install; \
		else \
			echo "shellcheck not found; skipping shellcheck"; \
		fi; \
		if command -v pytest >/dev/null 2>&1; then \
			echo "Running unit tests..."; \
			pytest -q tests/unit; \
		else \
			echo "pytest not found; skipping unit tests (install python-pytest or use CI)"; \
		fi; \
		echo "Static checks passed."

test-unit: ## Run offline unit tests (requires pytest)
	@if ! command -v pytest >/dev/null 2>&1; then \
		echo "pytest is required for test-unit (install python-pytest)" >&2; \
		exit 1; \
	fi
	@pytest -q tests/unit

check-packages: ## Verify every package exists in the configured Arch repositories
	@set -uo pipefail; fail=0; \
		for list in iso/packages.x86_64.minimal iso/packages.x86_64; do \
			while IFS= read -r pkg; do \
				[ -z "$$pkg" ] && continue; \
				if ! pacman --config iso/pacman.conf -Si "$$pkg" >/dev/null 2>&1; then \
					echo "Missing from repositories ($$list): $$pkg" >&2; \
					fail=1; \
				fi; \
			done < <(sed -e 's/#.*//' -e '/^[[:space:]]*$$/d' "$$list" | awk '{print $$1}'); \
		done; \
		if [ $$fail -ne 0 ]; then exit 1; fi; \
		echo "All packages exist in configured Arch repositories."

repo-build: ## Build local packages into build/repo/x86_64 (REPO_ARGS=--local|--srcinfo)
	./scripts/repo-build.sh $(REPO_ARGS)

build: ## Build the ISO (VARIANT=minimal|full)
	@set -euo pipefail; \
	if [ -z "$(WORK_DIR)" ]; then echo "WORK_DIR must not be empty" >&2; exit 1; fi; \
	if [ -d "$(WORK_DIR)" ]; then \
		echo "Cleaning previous work directory: $(WORK_DIR)"; \
		if [ "$$(id -u)" -eq 0 ]; then \
			rm -rf -- "$(WORK_DIR)"; \
		elif unshare --map-auto --map-root-user -- true 2>/dev/null; then \
			unshare --map-auto --map-root-user -- rm -rf -- "$(WORK_DIR)"; \
		else \
			rm -rf -- "$(WORK_DIR)"; \
		fi; \
	fi; \
	mkdir -p "$(OUT_DIR)"
	@echo "Building $(DISTRO_NAME) $(VERSION) ($(VARIANT), arch $(ARCH))..."
	@echo "Work directory: $(WORK_DIR)"
	@echo "Output directory: $(OUT_DIR)"
	LITHOS_VARIANT="$(VARIANT)" LITHOS_KERNEL_PARAMS="$(KERNEL_PARAMS)" \
		mkarchiso -v -w "$(WORK_DIR)" -o "$(OUT_DIR)" "$(PROFILE_DIR)"
	@echo "Build complete:"
	@ls -lh "$(OUT_DIR)"/*.iso

iso-info: ## Show built ISO size and SHA-256 checksum
	@if [ -z "$(ISO)" ] || [ ! -f "$(ISO)" ]; then \
		echo "No ISO found in $(OUT_DIR)/. Run 'make build' first." >&2; exit 1; \
	fi
	@ls -lh "$(ISO)"
	@sha256sum "$(ISO)"

test: test-bios ## Alias for test-bios

test-bios: ## Boot the ISO in QEMU using BIOS
	@if [ -z "$(ISO)" ] || [ ! -f "$(ISO)" ]; then \
		echo "No ISO found in $(OUT_DIR)/. Run 'make build' first." >&2; exit 1; \
	fi
	@echo "Booting $(ISO) in QEMU (BIOS, accel=$(QEMU_ACCEL), display=$(QEMU_DISPLAY))..."
	$(QEMU) \
		-m $(QEMU_MEM) -smp $(QEMU_SMP) \
		-machine q35,accel=$(QEMU_ACCEL) -cpu $(QEMU_CPU) \
		-drive file="$(ISO)",media=cdrom,if=ide -boot d \
		-netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
		-vga $(QEMU_VGA) $(QEMU_DISPLAY_ARGS) $(QEMU_EXTRA)

test-efi: ## Boot the ISO in QEMU using UEFI (OVMF)
	@if [ -z "$(ISO)" ] || [ ! -f "$(ISO)" ]; then \
		echo "No ISO found in $(OUT_DIR)/. Run 'make build' first." >&2; exit 1; \
	fi
	@if [ ! -f "$(OVMF_CODE)" ] || [ ! -f "$(OVMF_VARS)" ]; then \
		echo "OVMF firmware not found ($(OVMF_CODE), $(OVMF_VARS)). Install edk2-ovmf." >&2; exit 1; \
	fi
	@mkdir -p "$(WORK_DIR)"
	@cp -f "$(OVMF_VARS)" "$(OVMF_VARS_RUN)"
	@echo "Booting $(ISO) in QEMU (UEFI, accel=$(QEMU_ACCEL), display=$(QEMU_DISPLAY))..."
	$(QEMU) \
		-m $(QEMU_MEM) -smp $(QEMU_SMP) \
		-machine q35,accel=$(QEMU_ACCEL) -cpu $(QEMU_CPU) \
		-drive if=pflash,format=raw,readonly=on,file="$(OVMF_CODE)" \
		-drive if=pflash,format=raw,file="$(OVMF_VARS_RUN)" \
		-drive file="$(ISO)",media=cdrom,if=ide -boot d \
		-netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
		-vga $(QEMU_VGA) $(QEMU_DISPLAY_ARGS) $(QEMU_EXTRA)

clean: ## Remove build work, local package repo, and output directories (no sudo)
	@set -euo pipefail; \
	remove_tree() { \
		if [ -z "$$1" ]; then echo "Refusing to remove an empty path" >&2; return 1; fi; \
		if [ "$$(id -u)" -eq 0 ]; then \
			rm -rf -- "$$1"; \
		elif unshare --map-auto --map-root-user -- true 2>/dev/null; then \
			unshare --map-auto --map-root-user -- rm -rf -- "$$1"; \
		else \
			rm -rf -- "$$1"; \
		fi; \
	}; \
	remove_tree "$(WORK_DIR)"; \
	remove_tree "$(CURDIR)/build"; \
	remove_tree "$(OUT_DIR)"

install-deps: ## Install build dependencies on Arch Linux (runs ./setup.sh wrapper)
	./setup.sh
