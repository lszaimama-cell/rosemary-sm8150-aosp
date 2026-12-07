### AnyKernel3 Ramdisk Mod Script
## Rosemary (KernelSU) kernel for Redmi K20 Pro / Mi 9T Pro (raphael)

properties() { '
kernel.string=Rosemary KernelSU kernel for raphael
do.devicecheck=1
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=0
device.name1=raphael
device.name2=
device.name3=
device.name4=
device.name5=
supported.versions=
supported.patchlevels=
'; } # end properties

# --- pick the right boot node: AOSP ROMs usually drop the "bootdevice" symlink ---
BLOCK=""
for cand in /dev/block/by-name/boot /dev/block/bootdevice/by-name/boot /dev/block/platform/soc/1d84000.ufshc/by-name/boot; do
  if [ -e "$cand" ]; then BLOCK="$cand"; break; fi
done
if [ -z "$BLOCK" ]; then
  ui_print "!! cannot find boot partition, aborting";
  exit 1;
fi

IS_SLOT_DEVICE=0;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

ui_print "Rosemary: BLOCK=$BLOCK";
ui_print "Rosemary: current kernel: $(uname -r)";

. tools/ak3-core.sh;

dump_boot;
write_boot;

ui_print "Rosemary: kernel written, reboot to apply";
