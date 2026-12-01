#!/bin/sh
# mem_report.sh — використання пам'яті (методичка п.5.4) -> docs/metrics/memory.txt
# Потрібні: зібрані firmware/build (LTO, як прошивається) і firmware/build-su (make stackinfo, без LTO).
set -e
cd "$(dirname "$0")/.."
ELF=firmware/build/firmware.elf
OUT=docs/metrics/memory.txt
{
  echo "# Пам'ять прошивки $(strings $ELF | grep -m1 'BUILD fw')"
  echo; echo "## Заповнення регіонів (те саме, що -Wl,--print-memory-usage при збірці; тут — з ELF без перезбирання)"
  # без перезбирання (Wokwi перезапускає симуляцію при зміні ELF): лише читаємо ELF
  arm-none-eabi-size -A $ELF | awk '$1 ~ /^\.(isr_vector|text|rodata|ARM|init_array|fini_array|data)$/ {f+=$2} $1 ~ /^\.(data|bss|_user_heap_stack)$/ {r+=$2} END {printf "FLASH: %d B of 32768 (%.2f%%)\nRAM:   %d B of 12288 (%.2f%%) incl. reserved heap+stack\n", f, f*100/32768, r, r*100/12288}'
  echo; echo "## arm-none-eabi-size (text/data/bss)"
  arm-none-eabi-size $ELF
  echo; echo "## arm-none-eabi-size -A (секції)"
  arm-none-eabi-size -A $ELF | grep -v '^\.\(debug\|comment\|ARM.attributes\)'
  echo; echo "## За модулями (об'єктні файли без LTO, firmware/build-su; верхня оцінка, --gc-sections викине частину)"
  arm-none-eabi-size $(find firmware/build-su/obj -name '*.o' | sort) | sort -n -k1 | tail -25
  echo; echo "## 20 найбільших символів (LTO-збірка, десяткові байти)"
  arm-none-eabi-nm --size-sort -S --radix=d $ELF | tail -20
  echo; echo "## Змінні в RAM (b/B = .bss, d/D = .data)"
  arm-none-eabi-nm --size-sort -S --radix=d $ELF | grep -E ' [bBdD] ' | tail -15
  echo; echo "## Статична оцінка стека (-fstack-usage, -fcallgraph-info)"
  python3 tools/stack_static.py firmware/build-su
  echo; echo "## Найбільші кадри (.su)"
  cat $(find firmware/build-su -name '*.su') | sort -t"$(printf '\t')" -k2 -n | tail -12
} > $OUT 2>&1
echo "-> $OUT"
