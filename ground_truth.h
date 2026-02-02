/**
 * Genesis Q-Mem Ground Truth Ingestion System
 *
 * High-performance shared memory interface with cryptographic attestation.
 * Uses pointers for zero-copy access, NOT JSON serialization.
 */

#ifndef GROUND_TRUTH_H
#define GROUND_TRUTH_H

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <pthread.h>

#define GT_SHM_NAME "/genesis_ground_truth"
#define GT_MAX_ENTRIES 1024
#define GT_ENTRY_SIZE 4096
#define GT_SIGNATURE_SIZE 64  // Ed25519 signature
#define GT_HASH_SIZE 32       // SHA-256 hash

/**
 * Ground Truth Entry - Direct memory structure, no serialization
 */
typedef struct {
    uint64_t timestamp_ns;        // Nanosecond precision timestamp
    uint32_t entry_id;            // Unique entry identifier
    uint32_t data_len;            // Length of payload data
    uint8_t hash[GT_HASH_SIZE];   // SHA-256 of payload
    uint8_t signature[GT_SIGNATURE_SIZE]; // Ed25519 signature
    uint8_t verified;             // Attestation status (0=pending, 1=valid, 2=invalid)
    uint8_t _padding[3];          // Alignment
    void* data_ptr;               // Direct pointer to payload (within shm)
} __attribute__((packed)) gt_entry_t;

/**
 * Shared Memory Control Block
 */
typedef struct {
    uint64_t magic;               // 0x47454E45534D454D ("GENESMEM")
    uint32_t version;             // Protocol version
    uint32_t max_entries;         // Maximum number of entries
    uint32_t head;                // Write head (ring buffer)
    uint32_t tail;                // Read tail (ring buffer)
    uint64_t total_ingested;      // Total entries processed
    uint64_t total_verified;      // Total entries verified
    uint64_t total_rejected;      // Total entries rejected
    uint8_t pub_key[32];          // Ed25519 public key for verification
    pthread_mutex_t lock;         // Process-safe mutex
    gt_entry_t entries[GT_MAX_ENTRIES]; // Ring buffer of entries
} __attribute__((aligned(64))) gt_shm_t;

/**
 * Ground Truth Context - Opaque handle
 */
typedef struct gt_context gt_context_t;

/**
 * Initialize ground truth system
 *
 * @param pub_key Ed25519 public key for attestation (32 bytes), NULL to generate
 * @param create If true, create new shm; if false, attach to existing
 * @return Context handle or NULL on error
 */
gt_context_t* gt_init(const uint8_t* pub_key, bool create);

/**
 * Ingest ground truth data with attestation
 *
 * @param ctx Context handle
 * @param data Pointer to raw data (will be copied into shm)
 * @param len Length of data
 * @param signature Ed25519 signature (64 bytes), NULL to skip verification
 * @return Entry ID on success, 0 on error
 */
uint32_t gt_ingest(gt_context_t* ctx, const void* data, size_t len, const uint8_t* signature);

/**
 * Get direct pointer to entry data (zero-copy read)
 *
 * @param ctx Context handle
 * @param entry_id Entry identifier
 * @param out_len Output parameter for data length
 * @return Direct pointer into shared memory, or NULL if not found
 * @note Pointer is valid until entry is overwritten in ring buffer
 */
const void* gt_get_ptr(gt_context_t* ctx, uint32_t entry_id, size_t* out_len);

/**
 * Verify entry attestation
 *
 * @param ctx Context handle
 * @param entry_id Entry identifier
 * @return true if signature is valid, false otherwise
 */
bool gt_verify(gt_context_t* ctx, uint32_t entry_id);

/**
 * Get next unverified entry for processing
 *
 * @param ctx Context handle
 * @return Entry ID, or 0 if none available
 */
uint32_t gt_next_unverified(gt_context_t* ctx);

/**
 * Get statistics
 */
typedef struct {
    uint64_t total_ingested;
    uint64_t total_verified;
    uint64_t total_rejected;
    uint32_t pending_count;
    size_t shm_size_bytes;
} gt_stats_t;

void gt_get_stats(gt_context_t* ctx, gt_stats_t* stats);

/**
 * Cleanup and close
 */
void gt_close(gt_context_t* ctx);

/**
 * Unlink shared memory (for cleanup)
 */
void gt_unlink(void);

#endif /* GROUND_TRUTH_H */
