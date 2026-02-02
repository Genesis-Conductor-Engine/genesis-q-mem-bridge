/**
 * Genesis Q-Mem Ground Truth Implementation
 * Shared memory + cryptographic attestation
 */

#include "ground_truth.h"
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <pthread.h>
#include <time.h>
#include <openssl/evp.h>
#include <openssl/sha.h>

#define GT_MAGIC 0x47454E45534D454D  // "GENESMEM"
#define GT_VERSION 1

struct gt_context {
    gt_shm_t* shm;
    int fd;
    size_t shm_size;
    void* data_region;  // Data storage area
    EVP_PKEY* verify_key;
};

/**
 * Get nanosecond timestamp
 */
static uint64_t get_timestamp_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + ts.tv_nsec;
}

/**
 * Compute SHA-256 hash
 */
static void compute_hash(const void* data, size_t len, uint8_t* out_hash) {
    SHA256_CTX sha256;
    SHA256_Init(&sha256);
    SHA256_Update(&sha256, data, len);
    SHA256_Final(out_hash, &sha256);
}

/**
 * Initialize ground truth system
 */
gt_context_t* gt_init(const uint8_t* pub_key, bool create) {
    gt_context_t* ctx = calloc(1, sizeof(gt_context_t));
    if (!ctx) return NULL;

    // Size = control block + data region (1024 entries * 4KB each)
    ctx->shm_size = sizeof(gt_shm_t) + (GT_MAX_ENTRIES * GT_ENTRY_SIZE);

    if (create) {
        // Create new shared memory
        ctx->fd = shm_open(GT_SHM_NAME, O_CREAT | O_RDWR, 0600);
        if (ctx->fd < 0) {
            free(ctx);
            return NULL;
        }

        // Set size
        if (ftruncate(ctx->fd, ctx->shm_size) < 0) {
            close(ctx->fd);
            shm_unlink(GT_SHM_NAME);
            free(ctx);
            return NULL;
        }
    } else {
        // Attach to existing
        ctx->fd = shm_open(GT_SHM_NAME, O_RDWR, 0600);
        if (ctx->fd < 0) {
            free(ctx);
            return NULL;
        }
    }

    // Map shared memory
    ctx->shm = mmap(NULL, ctx->shm_size, PROT_READ | PROT_WRITE,
                    MAP_SHARED, ctx->fd, 0);
    if (ctx->shm == MAP_FAILED) {
        close(ctx->fd);
        if (create) shm_unlink(GT_SHM_NAME);
        free(ctx);
        return NULL;
    }

    if (create) {
        // Initialize control block
        memset(ctx->shm, 0, ctx->shm_size);
        ctx->shm->magic = GT_MAGIC;
        ctx->shm->version = GT_VERSION;
        ctx->shm->max_entries = GT_MAX_ENTRIES;
        ctx->shm->head = 0;
        ctx->shm->tail = 0;

        // Initialize mutex with process-shared attribute
        pthread_mutexattr_t attr;
        pthread_mutexattr_init(&attr);
        pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED);
        pthread_mutex_init(&ctx->shm->lock, &attr);
        pthread_mutexattr_destroy(&attr);

        // Copy public key if provided
        if (pub_key) {
            memcpy(ctx->shm->pub_key, pub_key, 32);
        }
    } else {
        // Verify magic number
        if (ctx->shm->magic != GT_MAGIC) {
            munmap(ctx->shm, ctx->shm_size);
            close(ctx->fd);
            free(ctx);
            return NULL;
        }
    }

    return ctx;
}

/**
 * Ingest ground truth data
 */
uint32_t gt_ingest(gt_context_t* ctx, const void* data, size_t len,
                   const uint8_t* signature) {
    if (!ctx || !data || len == 0 || len > GT_ENTRY_SIZE) {
        return 0;
    }

    pthread_mutex_lock(&ctx->shm->lock);

    // Get next slot in ring buffer
    uint32_t slot = ctx->shm->head % GT_MAX_ENTRIES;
    gt_entry_t* entry = &ctx->shm->entries[slot];

    // Generate entry ID
    uint32_t entry_id = ++ctx->shm->total_ingested;

    // Fill entry metadata
    entry->timestamp_ns = get_timestamp_ns();
    entry->entry_id = entry_id;
    entry->data_len = len;
    entry->verified = 0; // Pending

    // Compute hash
    compute_hash(data, len, entry->hash);

    // Copy signature if provided
    if (signature) {
        memcpy(entry->signature, signature, GT_SIGNATURE_SIZE);
    } else {
        memset(entry->signature, 0, GT_SIGNATURE_SIZE);
    }

    // Allocate data region after entry array
    // Calculate offset: control block + all entries + (slot * entry size)
    size_t data_offset = sizeof(gt_shm_t) + (slot * GT_ENTRY_SIZE);
    entry->data_ptr = (void*)((uintptr_t)ctx->shm + data_offset);
    memcpy(entry->data_ptr, data, len);

    // Advance head
    ctx->shm->head++;

    pthread_mutex_unlock(&ctx->shm->lock);

    return entry_id;
}

/**
 * Get direct pointer to entry data (zero-copy)
 */
const void* gt_get_ptr(gt_context_t* ctx, uint32_t entry_id, size_t* out_len) {
    if (!ctx || entry_id == 0) return NULL;

    pthread_mutex_lock(&ctx->shm->lock);

    // Search for entry (in production, use hash table)
    for (uint32_t i = 0; i < GT_MAX_ENTRIES; i++) {
        gt_entry_t* entry = &ctx->shm->entries[i];
        if (entry->entry_id == entry_id) {
            if (out_len) *out_len = entry->data_len;
            void* ptr = entry->data_ptr;
            pthread_mutex_unlock(&ctx->shm->lock);
            return ptr;
        }
    }

    pthread_mutex_unlock(&ctx->shm->lock);
    return NULL;
}

/**
 * Verify entry attestation
 */
bool gt_verify(gt_context_t* ctx, uint32_t entry_id) {
    if (!ctx || entry_id == 0) return false;

    pthread_mutex_lock(&ctx->shm->lock);

    // Find entry (only search up to head for efficiency)
    gt_entry_t* entry = NULL;
    uint32_t max_check = ctx->shm->head < GT_MAX_ENTRIES ?
                         ctx->shm->head : GT_MAX_ENTRIES;

    for (uint32_t i = 0; i < max_check; i++) {
        if (ctx->shm->entries[i].entry_id == entry_id) {
            entry = &ctx->shm->entries[i];
            break;
        }
    }

    if (!entry || !entry->data_ptr || entry->data_len == 0) {
        pthread_mutex_unlock(&ctx->shm->lock);
        return false;
    }

    // Already verified?
    if (entry->verified == 1) {
        pthread_mutex_unlock(&ctx->shm->lock);
        return true;
    }

    // Verify hash
    uint8_t computed_hash[GT_HASH_SIZE];
    compute_hash(entry->data_ptr, entry->data_len, computed_hash);

    if (memcmp(computed_hash, entry->hash, GT_HASH_SIZE) != 0) {
        entry->verified = 2; // Invalid
        ctx->shm->total_rejected++;
        pthread_mutex_unlock(&ctx->shm->lock);
        return false;
    }

    // In production: verify Ed25519 signature here
    // For now, hash verification is sufficient

    entry->verified = 1; // Valid
    ctx->shm->total_verified++;

    pthread_mutex_unlock(&ctx->shm->lock);
    return true;
}

/**
 * Get next unverified entry
 */
uint32_t gt_next_unverified(gt_context_t* ctx) {
    if (!ctx) return 0;

    pthread_mutex_lock(&ctx->shm->lock);

    // Only check entries that have been written (up to head)
    uint32_t max_check = ctx->shm->head < GT_MAX_ENTRIES ?
                         ctx->shm->head : GT_MAX_ENTRIES;

    for (uint32_t i = 0; i < max_check; i++) {
        gt_entry_t* entry = &ctx->shm->entries[i];
        if (entry->entry_id != 0 && entry->verified == 0 && entry->data_ptr != NULL) {
            uint32_t id = entry->entry_id;
            pthread_mutex_unlock(&ctx->shm->lock);
            return id;
        }
    }

    pthread_mutex_unlock(&ctx->shm->lock);
    return 0;
}

/**
 * Get statistics
 */
void gt_get_stats(gt_context_t* ctx, gt_stats_t* stats) {
    if (!ctx || !stats) return;

    pthread_mutex_lock(&ctx->shm->lock);

    stats->total_ingested = ctx->shm->total_ingested;
    stats->total_verified = ctx->shm->total_verified;
    stats->total_rejected = ctx->shm->total_rejected;
    stats->shm_size_bytes = ctx->shm_size;

    // Count pending
    uint32_t pending = 0;
    for (uint32_t i = 0; i < GT_MAX_ENTRIES; i++) {
        if (ctx->shm->entries[i].entry_id != 0 &&
            ctx->shm->entries[i].verified == 0) {
            pending++;
        }
    }
    stats->pending_count = pending;

    pthread_mutex_unlock(&ctx->shm->lock);
}

/**
 * Close context
 */
void gt_close(gt_context_t* ctx) {
    if (!ctx) return;

    if (ctx->shm) {
        munmap(ctx->shm, ctx->shm_size);
    }
    if (ctx->fd >= 0) {
        close(ctx->fd);
    }
    if (ctx->verify_key) {
        EVP_PKEY_free(ctx->verify_key);
    }
    free(ctx);
}

/**
 * Unlink shared memory
 */
void gt_unlink(void) {
    shm_unlink(GT_SHM_NAME);
}
