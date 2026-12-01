CC = gcc
LD = ld
CFLAGS = -Os -ffreestanding -fshort-wchar -fno-stack-protector -mno-red-zone -fno-asynchronous-unwind-tables -fno-ident -fno-pic -mcmodel=large

all: EFI/BOOT/BOOTX64.EFI

brightness_test.o: brightness_test.c brightness_fragment.h
	$(CC) $(CFLAGS) -c $< -o $@

EFI/BOOT/BOOTX64.EFI: brightness_test.o
	mkdir -p EFI/BOOT
	$(LD) -mi386pep --subsystem 10 --image-base 0x10000000 -e efi_main $< -o $@
