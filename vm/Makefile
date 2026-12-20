CC = gcc
CFLAGS = -O2 -Wall -Wextra -std=c11 -D_GNU_SOURCE
ASAN_FLAGS = -O1 -g -fsanitize=address,undefined -Wall -Wextra -std=c11 -D_GNU_SOURCE
SRCS = main.c vm.c value.c loader.c panini.c
HDRS = vm.h value.h loader.h opcodes.h panini.h
TARGET = sansvm
ASAN_TARGET = sansvm_asan

$(TARGET): $(SRCS) $(HDRS)
	$(CC) $(CFLAGS) -o $(TARGET) $(SRCS) -lm

# AddressSanitizer + UBSan build for debugging memory/overflow bugs.
$(ASAN_TARGET): $(SRCS) $(HDRS)
	$(CC) $(ASAN_FLAGS) -o $(ASAN_TARGET) $(SRCS) -lm

asan: $(ASAN_TARGET)

all: $(TARGET) $(ASAN_TARGET)

clean:
	rm -rf $(TARGET) $(ASAN_TARGET) $(ASAN_TARGET).dSYM

.PHONY: asan all clean
