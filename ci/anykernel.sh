### AnyKernel3 Ramdisk Mod Script
## Rosemary (KernelSU) kernel for Redmi K20 Pro / Mi 9T Pro (raphael)

properties() { '
kernel.string=Rosemary KernelSU kernel for raphael
do.devicecheck=1
do.cleanup=1
device.name1=raphael
device.name2=raphaelin
supported.versions=11 - 17
'; } # end properties

BLOCK=/dev/block/bootdevice/by-name/boot;
IS_SLOT_DEVICE=0;
NO_BLOCK_DISPLAY=1;

. tools/ak3-core.sh;
. tools/ak3-custom.sh;

patch_dtb;

split_boot;
flash_boot;

# dtbo (panel timings: 60/75/90Hz)
flash_dtbo;

clean_cache;
