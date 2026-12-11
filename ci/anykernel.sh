### AnyKernel3 script for Rosemary (MIUI-tree kernel on dynamic-partition ROM)

properties() { '
kernel.string=Rosemary Kernel (KSU+SUSFS+KCAL)
do.devicecheck=1
do.modules=0
do.systemless=1
do.cleanup=1
do.cleanuponabort=1
device.name1=raphael
device.name2=raphaelin
supported.versions=
supported.patchlevels=
'; }

BLOCK=/dev/block/bootdevice/by-name/boot
IS_SLOT_DEVICE=0
RAMDISK_COMPRESSION=auto
PATCH_VBMETA_FLAG=auto
NO_BLOCK_DISPLAY=1

. tools/ak3-core.sh

ui_print '  --- Rosemary Kernel ---'
ui_print '   [*] Unpacking boot image...'
split_boot

has_ramdisk=0
if [ -f $SPLITIMG/ramdisk.cpio ] || [ -f $SPLITIMG/ramdisk.cpio.gz ] || [ -d $SPLITIMG/vendor_ramdisk ]; then
  unpack_ramdisk
  has_ramdisk=1
fi

# dynamic-partition ROM always keeps a ramdisk
ui_print '   [*] ROM type: dynamic partitions'

# 1. attach our DTB to the kernel (MIUI kernel needs its own dtb)
if [ -s $AKHOME/dtb.img ] || [ -s $AKHOME/dtb ]; then
  if [ -s $AKHOME/dtb.img ]; then DTB=$AKHOME/dtb.img; else DTB=$AKHOME/dtb; fi
  ui_print "   [*] Attaching $(basename $DTB) to kernel"
  cat $AKHOME/Image.gz $DTB > $AKHOME/Image.gz-dtb
  if [ -f $SPLITIMG/dtb ]; then
    ui_print '   [*] Boot has a DTB section: replacing it'
    cp -f $DTB $AKHOME/dtb
  fi
else
  ui_print '   [!] No dtb found in package'
fi

# 2. cmdline for dynamic partitions
patch_cmdline force_initramfs force_initramfs

for a in msm_poweroff.reboot_to_recovery printk.devkmsg ignore_loglevel \
    thermal_gate.mode msm_lmh_dcvs.hi_thresh_mc; do
  patch_cmdline $a ""
done

# 3. write
rm -f $AKHOME/dtb.img $AKHOME/dtb $AKHOME/dtbs-*
if [ $has_ramdisk = 1 ]; then
  [ -f $AKHOME/dtbo.img ] && ui_print '   [*] Writing dtbo image...'
  ui_print '   [*] Writing boot image...'
  write_boot
else
  [ -f $AKHOME/dtbo.img ] && ui_print '   [*] No ramdisk: keeping ROM dtbo'
  ui_print '   [*] Writing boot image...'
  flash_boot
fi

ui_print '   [+] Done. Reboot to system.'
