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

check: ## Run static checks (shell/Python/installer YAML/ruff/PKGBUILD/GRUB/QML/package lists/version sync)
	@set -euo pipefail; \
		echo "Checking shell syntax..."; \
		bash -n iso/profiledef.sh iso/airootfs/root/customize_airootfs.sh iso/airootfs/usr/local/bin/lithos-install setup.sh scripts/setup-host.sh scripts/repo-build.sh scripts/repo-publish-check.sh scripts/package-smoke.sh scripts/qemu-smoke.sh scripts/build-iso.sh scripts/prepare-build-keyring.sh; \
		sh -n packages/lithos-branding/lithos-os-release packages/lithos-hooks/lithos-plymouth-theme packages/lithos-hooks/lithos-systemd-boot packages/lithos-keyring/lithos-keyring.install; \
		bash -n packages/lithos-plymouth-theme/lithos-plymouth-theme.mkinitcpio; \
		echo "Checking Python syntax..."; \
		python3 -B -c 'import ast, pathlib; paths = [pathlib.Path("tools/lithpkg/lithpkg.py"), *sorted(pathlib.Path("installer").rglob("*.py")), *sorted(pathlib.Path("tests").rglob("*.py"))]; [ast.parse(p.read_text(encoding="utf-8"), filename=str(p)) for p in paths]'; \
		python3 tools/lithpkg/lithpkg.py --version; \
		echo "Checking installer YAML..."; \
		if python3 -c 'import yaml' >/dev/null 2>&1; then \
			python3 -B -c 'import pathlib, yaml; paths = [pathlib.Path("installer/calamares/settings.conf"), pathlib.Path("installer/calamares/modules/users.conf"), pathlib.Path("installer/calamares/modules/removeuser.conf"), pathlib.Path("installer/calamares/modules/lithos_postinstall/module.desc"), pathlib.Path("installer/calamares/modules/lithos_verify/module.desc"), pathlib.Path("installer/calamares/branding/lithos/branding.desc")]; [yaml.safe_load(p.read_text(encoding="utf-8")) for p in paths]'; \
		else \
			echo "PyYAML not found; skipping installer YAML validation (install python-yaml)"; \
		fi; \
		echo "Checking Python lint and formatting..."; \
		if command -v ruff >/dev/null 2>&1; then \
			ruff check tools installer tests; \
			ruff format --check tools installer tests; \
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
		live_sddm_subtitle_version=$$(sed -n 's/^subtitle=.*v\([0-9][0-9.]*\)$$/\1/p' iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user); \
		branding_version=$$(python3 -c 'import json; print(json.load(open("packages/lithos-branding/branding.json"))["version"])'); \
		branding_pkgver=$$(sed -n 's/^pkgver=//p' packages/lithos-branding/PKGBUILD); \
		if [ "$$iso_version" != "$(VERSION)" ] || [ "$$os_version" != "$(VERSION)" ] || [ "$$live_sddm_subtitle_version" != "$(VERSION)" ] || [ "$$branding_version" != "$(VERSION)" ] || [ "$$branding_pkgver" != "$(VERSION)" ]; then \
			echo "Version mismatch: Makefile=$(VERSION) iso/profiledef.sh=$$iso_version os-release=$$os_version live SDDM subtitle=$$live_sddm_subtitle_version branding.json=$$branding_version lithos-branding/PKGBUILD=$$branding_pkgver" >&2; \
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
			qmllint packages/lithos-sddm-theme/Main.qml; \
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
		echo "Checking all published packages/ entries are in both ISO package lists..."; \
		local_pkgs=$$(awk '$$1 == "pkgname" && $$2 == "=" { print $$3 }' packages/*/.SRCINFO | sort -u); \
		prepublication_pkgs="lithos-calamares lithos-calamares-config"; \
		for list in iso/packages.x86_64.minimal iso/packages.x86_64; do \
			for pkg in $$local_pkgs; do \
				if printf '%s\n' $$prepublication_pkgs | grep -qxF "$$pkg"; then \
					continue; \
				fi; \
				if ! sed -e 's/#.*//' -e 's/[[:space:]]//g' "$$list" | grep -qx "$$pkg"; then \
					echo "Missing local package $$pkg from $$list" >&2; \
					exit 1; \
				fi; \
			done; \
		done; \
		for pkg in $$prepublication_pkgs; do \
			for list in iso/packages.x86_64.minimal iso/packages.x86_64; do \
				if sed -e 's/#.*//' -e 's/[[:space:]]//g' "$$list" | grep -qx "$$pkg"; then \
					echo "Pre-publication package $$pkg must not be wired into $$list before Phase 2B-2" >&2; \
					exit 1; \
				fi; \
			done; \
		done; \
		echo "Checking package-source symlink isolation..."; \
		unexpected_links=$$(find packages -type l | grep -Ev '^packages/lithpkg/lithpkg.py$$|^packages/lithos-calamares-config/[^/]+$$' || true); \
		if [ -n "$$unexpected_links" ]; then \
			echo "Unexpected package symlink(s): $$unexpected_links" >&2; \
			exit 1; \
		fi; \
		if [ ! -L packages/lithpkg/lithpkg.py ] || [ "$$(readlink packages/lithpkg/lithpkg.py)" != "../../tools/lithpkg/lithpkg.py" ]; then \
			echo "packages/lithpkg/lithpkg.py must link to ../../tools/lithpkg/lithpkg.py" >&2; \
			exit 1; \
		fi; \
		for link in packages/lithos-calamares-config/*; do \
			[ -L "$$link" ] || continue; \
			target=$$(readlink "$$link"); \
			case "$$target" in \
				../../installer/calamares/*) ;; \
				*) echo "$$link must use a relative installer/calamares target, got $$target" >&2; exit 1 ;; \
			esac; \
			[ -e "$$link" ] || { echo "Dangling package source symlink: $$link" >&2; exit 1; }; \
			resolved=$$(realpath -m "$$link"); \
			case "$$resolved" in \
				"$$PWD/installer/calamares/"*) ;; \
				*) echo "$$link resolves outside installer/calamares: $$resolved" >&2; exit 1 ;; \
			esac; \
		done; \
		echo "Checking pacman signature policy and [lithos] wiring..."; \
		for conf in iso/pacman.conf iso/airootfs/usr/share/lithos/config/pacman.conf; do \
			if grep -Ev '^[[:space:]]*#' "$$conf" | grep -Eq 'TrustAll|(^|[[:space:]])SigLevel[[:space:]]*=[[:space:]]*(Never|Optional)([[:space:]]|$$)'; then \
				echo "Unsafe pacman SigLevel/TrustAll in $$conf" >&2; \
				exit 1; \
			fi; \
			grep -Eq '^\[lithos\]$$' "$$conf" || { echo "Missing [lithos] in $$conf" >&2; exit 1; }; \
			grep -Eq 'SigLevel[[:space:]]*=[[:space:]]*Required DatabaseOptional' "$$conf" || { echo "Missing Required DatabaseOptional in $$conf" >&2; exit 1; }; \
		done; \
		grep -Eq '^Server[[:space:]]*=[[:space:]]*https://' packages/lithos-mirrorlist/lithos-mirrorlist || { echo "lithos-mirrorlist has no active HTTPS Server" >&2; exit 1; }; \
		if grep -Ev '^[[:space:]]*#' packages/lithos-mirrorlist/lithos-mirrorlist | grep -Eq '^Server[[:space:]]*=[[:space:]]*http://'; then \
			echo "lithos-mirrorlist contains an insecure HTTP Server" >&2; \
			exit 1; \
		fi; \
		if command -v shellcheck >/dev/null 2>&1; then \
			echo "Running shellcheck..."; \
			shellcheck -S warning setup.sh scripts/setup-host.sh scripts/repo-build.sh scripts/repo-publish-check.sh scripts/package-smoke.sh scripts/qemu-smoke.sh scripts/build-iso.sh scripts/prepare-build-keyring.sh iso/profiledef.sh iso/airootfs/root/customize_airootfs.sh iso/airootfs/usr/local/bin/lithos-install packages/lithos-branding/lithos-os-release packages/lithos-hooks/lithos-plymouth-theme packages/lithos-hooks/lithos-systemd-boot packages/lithos-plymouth-theme/lithos-plymouth-theme.mkinitcpio packages/lithos-keyring/lithos-keyring.install; \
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

test-unit: ## Run offline unit tests including installer core/verifier tests (requires pytest)
	@if ! command -v pytest >/dev/null 2>&1; then \
		echo "pytest is required for test-unit (install python-pytest)" >&2; \
		exit 1; \
	fi
	@pytest -q tests/unit

check-packages: ## Verify ISO packages and PKGBUILD dependencies exist in configured Arch repositories
	@set -uo pipefail; fail=0; \
		local_pkgs=$$(awk '$$1 == "pkgname" && $$2 == "=" { print $$3 }' packages/*/.SRCINFO | sort -u); \
		for list in iso/packages.x86_64.minimal iso/packages.x86_64; do \
			while IFS= read -r pkg; do \
				[ -z "$$pkg" ] && continue; \
				if printf '%s\n' "$$local_pkgs" | grep -qxF "$$pkg"; then \
					continue; \
				fi; \
				if ! pacman --config iso/pacman.conf -Si "$$pkg" >/dev/null 2>&1; then \
					echo "Missing from repositories ($$list): $$pkg" >&2; \
					fail=1; \
				fi; \
			done < <(sed -e 's/#.*//' -e '/^[[:space:]]*$$/d' "$$list" | awk '{print $$1}'); \
		done; \
		echo "Checking PKGBUILD dependency names..."; \
		dependency_pkgs=$$(awk '$$1 ~ /^(depends|makedepends|checkdepends|optdepends)(_[^[:space:]]+)?$$/ && $$2 == "=" { print $$3 }' packages/*/.SRCINFO | sed -E 's/[<>=:].*$$//' | sort -u); \
		for pkg in $$dependency_pkgs; do \
			[ -z "$$pkg" ] && continue; \
			if printf '%s\n' "$$local_pkgs" | grep -qxF "$$pkg"; then \
				continue; \
			fi; \
			providers=$$(pacman --config iso/pacman.conf -Ssq "^$$pkg$$" 2>/dev/null || true); \
			if ! pacman --config iso/pacman.conf -Si "$$pkg" >/dev/null 2>&1 && [ -z "$$providers" ]; then \
				echo "Missing PKGBUILD dependency from repositories: $$pkg" >&2; \
				fail=1; \
			fi; \
		done; \
		if [ $$fail -ne 0 ]; then exit 1; fi; \
		echo "All ISO packages and PKGBUILD dependencies exist in configured Arch repositories (local packages/ verified separately)."

repo-build: ## Build local packages into build/repo/x86_64 (REPO_ARGS=--local|--srcinfo)
	./scripts/repo-build.sh $(REPO_ARGS)

build: ## Build the ISO (VARIANT=minimal|full)
	@echo "Building $(DISTRO_NAME) $(VERSION) ($(VARIANT), arch $(ARCH))..."
	@LITHOS_VARIANT="$(VARIANT)" LITHOS_KERNEL_PARAMS="$(KERNEL_PARAMS)" \
		./scripts/build-iso.sh --work-dir "$(WORK_DIR)" --out-dir "$(OUT_DIR)" --profile "$(PROFILE_DIR)"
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
