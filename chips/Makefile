# Збірка моделей для Wokwi: make -C chips
# Потрібен clang з ціллю wasm32 і wasm-ld (lld), напр. wasi-sdk. libc не використовується.
CLANG ?= clang
CHIPS = w25q64.chip.wasm bench-fixture.chip.wasm
all: $(CHIPS)
%.chip.wasm: %.chip.c wokwi-api.h
	$(CLANG) --target=wasm32-unknown-wasi -O2 -nostdlib -ffreestanding \
	  -Wall -Wextra -Wno-unused-parameter -Wno-unused-function \
	  -Wl,--import-memory -Wl,--export-table -Wl,--no-entry \
	  -o $@ $<
.PHONY: all clean
clean:
	rm -f $(CHIPS)
