for p in /system_root/system/build.prop /system_root/system/system_ext/etc/build.prop /vendor/odm/etc/build.prop /vendor/build.prop /vendor/vendor_dlkm/etc/build.prop /system_root/system/product/etc/build.prop /system_root/system/product/build.prop; do
 if [ -f "$p" ]; then
  sed -e '/^[[:space:]]*org[.]elixir[.][^=]*=/d' -e '/^[[:space:]]*ro[.]elixir[.][^=]*=/d' "$p" > "$d/clean.prop";
  cat "$d/clean.prop" > "$p";
  rm -f "$d/clean.prop";
  awk -F= '$1 ~ /^[[:space:]]*org[.]elixir[.]/ || $1 ~ /^[[:space:]]*ro[.]elixir[.]/ {bad=1} END {exit bad}' "$p";
  sha256sum "$p" >> "$d/applied.sha";
 fi;
done;
