CC = gcc
LD = ld
OBJCOPY = objcopy
CFLAGS = -c -O2 -fno-asynchronous-unwind-tables -fno-exceptions \
         -fno-stack-protector -nostdlib -ffreestanding \
         -falign-functions=1 -falign-jumps=1 -falign-loops=1

all: sans_rt.bin sans_rt_offsets.txt

sans_rt.o: sans_rt.c
	$(CC) $(CFLAGS) -o $@ $<

sans_rt.elf: sans_rt.o sans_rt.ld
	$(LD) -T sans_rt.ld -o $@ $< 2>/dev/null || \
	$(LD) -T sans_rt.ld -o $@ $<

sans_rt.bin: sans_rt.elf
	$(OBJCOPY) -O binary --only-section=.text --only-section=.rodata $< $@

sans_rt_offsets.txt: sans_rt.elf
	@echo "# Runtime function offsets (relative to code section start 0x400078)" > $@
	@nm $< | sort | grep ' T ' | while read addr type name; do \
		offset=$$((0x$$addr - 0x400078)); \
		echo "$$name $$offset"; \
	done >> $@

clean:
	rm -f sans_rt.o sans_rt.elf sans_rt.bin sans_rt_offsets.txt

.PHONY: all clean
