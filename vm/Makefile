CC = gcc
CFLAGS = -O2 -Wall -Wextra -std=c11 -D_GNU_SOURCE
SRCS = main.c vm.c value.c loader.c
TARGET = sansvm

$(TARGET): $(SRCS) vm.h value.h loader.h opcodes.h
	$(CC) $(CFLAGS) -o $(TARGET) $(SRCS)

clean:
	rm -f $(TARGET)

.PHONY: clean
