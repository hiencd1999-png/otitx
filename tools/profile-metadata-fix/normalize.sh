SOC_PLATFORM=$(awk -F= '$1=="platform" {sub(/\r$/, "", $2); print tolower($2); exit}' /system_root/system/etc/PchangerIdentity.properties);
SOC_VENDOR=;
case "$SOC_PLATFORM" in
 sm[0-9]*|msm[0-9]*|sdm[0-9]*|apq[0-9]*) SOC_VENDOR=Qualcomm ;;
 mt[0-9]*) SOC_VENDOR=MediaTek ;;
 exynos[0-9]*|samsungexynos[0-9]*) SOC_VENDOR=Samsung ;;
esac;
WP_OLD=/system_root/system/product/etc/otistx/wallpaper.png;
WP_NEW=/system_root/system/product/etc/wallpaper.png;
if [ -f "$WP_OLD" ]; then
 [ ! -L "$WP_OLD" ];
 [ ! -L "$WP_NEW" ];
 [ "$(sha256sum "$WP_OLD" | awk '{print $1}')" = bf19a09a6a8ad232407c8d3291a2a9ffadd08270be2ee03e1007aa5092c11557 ];
 if [ -e "$WP_NEW" ]; then
  [ -f "$WP_NEW" ];
  cmp -s "$WP_OLD" "$WP_NEW";
 else
  cp -p "$WP_OLD" "$WP_NEW";
  chown 0:0 "$WP_NEW";
  chmod 0644 "$WP_NEW";
  chcon u:object_r:system_file:s0 "$WP_NEW" >/dev/null 2>&1 || true;
  ls -Zd "$WP_NEW" | grep -q 'u:object_r:system_file:s0';
 fi;
 cmp -s "$WP_OLD" "$WP_NEW";
 rm -f "$WP_OLD";
fi;
WP_READY=0;
if [ -f "$WP_NEW" ]; then WP_READY=1; sha256sum "$WP_NEW" >> "$d/applied.sha"; fi;
for p in /system_root/system/build.prop /system_root/system/system_ext/etc/build.prop /vendor/odm/etc/build.prop /vendor/build.prop /vendor/vendor_dlkm/etc/build.prop /system_root/system/product/etc/build.prop /system_root/system/product/build.prop; do
 if [ -f "$p" ]; then
  SOC_ADD=0;
  if [ "$p" = /system_root/system/build.prop ]; then SOC_ADD=1; fi;
  awk -v soc="$SOC_VENDOR" -v add="$SOC_ADD" -v ready="$WP_READY" '
   /^[[:space:]]*ro[.]soc[.]manufacturer[[:space:]]*=/ && soc!="" {if (!seen++) print "ro.soc.manufacturer=" soc; next}
   /^[[:space:]]*ro[.]config[.]wallpaper[[:space:]]*=/ {v=$0; sub(/^[^=]*=[[:space:]]*/, "", v); sub(/[[:space:]]*$/, "", v); if (v=="/product/etc/otistx/wallpaper.png") {if (!ready) {print "Missing migrated wallpaper" > "/dev/stderr"; exit 77}; print "ro.config.wallpaper=/product/etc/wallpaper.png"; next}}
   {print}
   END {if (soc!="" && add && !seen) print "ro.soc.manufacturer=" soc}
  ' "$p" > "$d/metadata.prop";
  cat "$d/metadata.prop" > "$p";
  rm -f "$d/metadata.prop";
 fi;
done;
