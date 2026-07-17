CC = gcc
CFLAGS = -O2 -Wall -Wextra -std=c11 -D_GNU_SOURCE
ASAN_FLAGS = -O1 -g -fsanitize=address,undefined -Wall -Wextra -std=c11 -D_GNU_SOURCE
SRCS = main.c vm.c value.c loader.c
HDRS = vm.h value.h loader.h opcodes.h
TARGET = sansvm
ASAN_TARGET = sansvm_asan

$(TARGET): $(SRCS) $(HDRS)
	$(CC) $(CFLAGS) -o $(TARGET) $(SRCS)

# AddressSanitizer + UBSan build for debugging memory/overflow bugs.
$(ASAN_TARGET): $(SRCS) $(HDRS)
	$(CC) $(ASAN_FLAGS) -o $(ASAN_TARGET) $(SRCS)

asan: $(ASAN_TARGET)

all: $(TARGET) $(ASAN_TARGET)

clean:
	rm -f $(TARGET) $(ASAN_TARGET)

.PHONY: asan all clean
