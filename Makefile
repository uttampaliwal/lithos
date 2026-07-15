# Lithos Build System
# Makefile for building the Lithos ISO using archiso

# Configuration
DISTRO_NAME = Lithos
DISTRO_VERSION = 1.0
ARCH = x86_64
WORK_DIR = /tmp/lithos-work
OUT_DIR = out

# Colors for output
RED = \033[0;31m
GREEN = \033[0;32m
YELLOW = \033[1;33m
BLUE = \033[0;34m
NC = \033[0m

.PHONY: help clean build test install-deps update-mirrorlist

help: ## Show this help message
	@echo "$(BLUE)$(DISTRO_NAME) Build System$(NC)"
	@echo ""
	@echo "$(GREEN)Available targets:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-20s$(NC) %s\n", $$1, $$2}'

clean: ## Clean build artifacts
	@echo "$(RED)Cleaning build directory...$(NC)"
	sudo rm -rf $(WORK_DIR) $(OUT_DIR)
	@echo "$(GREEN)Clean complete$(NC)"

build: ## Build the Lithos ISO
	@echo "$(YELLOW)Building $(DISTRO_NAME) ISO...$(NC)"
	@echo "$(BLUE)This may take 30-60 minutes depending on your system$(NC)"
	@echo "$(BLUE)Working directory: $(WORK_DIR)$(NC)"
	@echo "$(BLUE)Output directory: $(OUT_DIR)$(NC)"
	@echo ""
	@echo "$(GREEN)[1/3] Creating work directory...$(NC)"
	mkdir -p $(WORK_DIR) $(OUT_DIR)
	@echo "$(GREEN)[2/3] Running mkarchiso...$(NC)"
	sudo mkarchiso -v -w $(WORK_DIR) -o $(OUT_DIR) .
	@echo "$(GREEN)[3/3] Build complete!$(NC)"
	@echo ""
	@echo "$(GREEN)ISO files:$(NC)"
	ls -lh $(OUT_DIR)/*.iso 2>/dev/null || echo "No ISO files found"

test: ## Test ISO in QEMU
	@echo "$(YELLOW)Testing ISO in QEMU...$(NC)"
	@if [ ! -f $(OUT_DIR)/*.iso ]; then \
		echo "$(RED)No ISO found. Run 'make build' first$(NC)"; \
		exit 1; \
	fi
	qemu-system-x86_64 \
		-m 8192 \
		-smp 8 \
		-cpu host \
		-enable-kvm \
		-drive file=$(wildcard $(OUT_DIR)/*.iso),media=cdrom,if=ide \
		-boot d \
		-net nic,model=virtio \
		-net user \
		-vga virtio \
		-display gtk

test-bios: ## Test ISO in QEMU (BIOS mode)
	@echo "$(YELLOW)Testing ISO in QEMU (BIOS)...$(NC)"
	@if [ ! -f $(OUT_DIR)/*.iso ]; then \
		echo "$(RED)No ISO found. Run 'make build' first$(NC)"; \
		exit 1; \
	fi
	qemu-system-x86_64 \
		-m 8192 \
		-smp 8 \
		-cpu host \
		-enable-kvm \
		-drive file=$(wildcard $(OUT_DIR)/*.iso),media=cdrom,if=ide \
		-boot d \
		-net nic,model=virtio \
		-net user \
		-vga virtio \
		-display gtk \
		-bios /usr/share/qemu/OVMF.fd

test-efi: ## Test ISO in QEMU (UEFI mode)
	@echo "$(YELLOW)Testing ISO in QEMU (UEFI)...$(NC)"
	@if [ ! -f $(OUT_DIR)/*.iso ]; then \
		echo "$(RED)No ISO found. Run 'make build' first$(NC)"; \
		exit 1; \
	fi
	qemu-system-x86_64 \
		-m 8192 \
		-smp 8 \
		-cpu host \
		-enable-kvm \
		-drive file=$(wildcard $(OUT_DIR)/*.iso),media=cdrom,if=ide \
		-boot d \
		-net nic,model=virtio \
		-net user \
		-vga virtio \
		-display gtk \
		-bios /usr/share/edk2/x64/OVMF_CODE.fd

install-deps: ## Install build dependencies
	@echo "$(YELLOW)Installing build dependencies...$(NC)"
	sudo pacman -S --needed --noconfirm \
		archiso \
		cpio \
		gzip \
		xorriso \
		mtools \
		fdisk \
		grub \
		efibootmgr \
		squashfs-tools \
		qemu-full \
		edk2-ovmf
	@echo "$(GREEN)Dependencies installed$(NC)"

update-mirrorlist: ## Update pacman mirrorlist
	@echo "$(YELLOW)Updating mirrorlist...$(NC)"
	sudo reflector --latest 10 --protocol https --sort rate --save /etc/pacman.d/mirrorlist
	@echo "$(GREEN)Mirrorlist updated$(NC)"

iso-info: ## Show ISO information
	@if [ -f $(OUT_DIR)/*.iso ]; then \
		echo "$(GREEN)ISO Files:$(NC)"; \
		ls -lh $(OUT_DIR)/*.iso; \
		echo ""; \
		echo "$(GREEN)ISO Checksum:$(NC)"; \
		sha256sum $(OUT_DIR)/*.iso; \
	else \
		echo "$(RED)No ISO found$(NC)"; \
	fi

create-usb: ## Create bootable USB (DANGEROUS - will destroy data)
	@echo "$(RED)WARNING: This will destroy all data on the target USB drive!$(NC)"
	@read -p "Enter USB device (e.g., /dev/sdb): " usb_device; \
	echo "$(YELLOW)Writing ISO to $$usb_device...$(NC)"; \
	sudo dd if=$(wildcard $(OUT_DIR)/*.iso) of=$$usb_device bs=4M status=progress oflag=sync
	@echo "$(GREEN)USB created successfully!$(NC)"
