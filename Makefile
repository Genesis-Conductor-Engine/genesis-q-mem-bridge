# Genesis Q-Mem Ground Truth Build System

CC = gcc
CFLAGS = -Wall -Wextra -O3 -fPIC -pthread
LDFLAGS = -shared -lssl -lcrypto -pthread

TARGET = libgroundtruth.so
SOURCES = ground_truth.c
HEADERS = ground_truth.h
OBJECTS = $(SOURCES:.c=.o)

.PHONY: all clean test install

all: $(TARGET)

$(TARGET): $(OBJECTS)
	$(CC) $(OBJECTS) -o $@ $(LDFLAGS)
	@echo "✓ Built $@"

%.o: %.c $(HEADERS)
	$(CC) $(CFLAGS) -c $< -o $@

test: $(TARGET)
	@echo "Running Python test..."
	python3 ground_truth_py.py

clean:
	rm -f $(OBJECTS) $(TARGET)
	rm -f /dev/shm/genesis_ground_truth
	@echo "✓ Cleaned build artifacts and shared memory"

install: $(TARGET)
	cp $(TARGET) /usr/local/lib/
	cp $(HEADERS) /usr/local/include/
	ldconfig
	@echo "✓ Installed to /usr/local"

# Development helpers
shm-status:
	@echo "Shared memory status:"
	@ls -lh /dev/shm/ | grep genesis || echo "No Genesis shm found"

shm-clean:
	@echo "Cleaning all Genesis shared memory..."
	rm -f /dev/shm/genesis_*
	@echo "✓ Done"
