"""
Genesis Q-Mem Ground Truth - Python Bindings
Direct pointer-based access via ctypes, NO JSON serialization
"""

import ctypes
import os
from ctypes import c_void_p, c_uint32, c_uint64, c_uint8, c_size_t, c_bool, POINTER, Structure

# Load shared library
_lib_path = os.path.join(os.path.dirname(__file__), "libgroundtruth.so")
_lib = ctypes.CDLL(_lib_path)

# Constants
GT_HASH_SIZE = 32
GT_SIGNATURE_SIZE = 64

class GTStats(Structure):
    """Statistics structure"""
    _fields_ = [
        ("total_ingested", c_uint64),
        ("total_verified", c_uint64),
        ("total_rejected", c_uint64),
        ("pending_count", c_uint32),
        ("shm_size_bytes", c_size_t),
    ]

# Function prototypes
_lib.gt_init.argtypes = [POINTER(c_uint8), c_bool]
_lib.gt_init.restype = c_void_p

_lib.gt_ingest.argtypes = [c_void_p, c_void_p, c_size_t, POINTER(c_uint8)]
_lib.gt_ingest.restype = c_uint32

_lib.gt_get_ptr.argtypes = [c_void_p, c_uint32, POINTER(c_size_t)]
_lib.gt_get_ptr.restype = c_void_p

_lib.gt_verify.argtypes = [c_void_p, c_uint32]
_lib.gt_verify.restype = c_bool

_lib.gt_next_unverified.argtypes = [c_void_p]
_lib.gt_next_unverified.restype = c_uint32

_lib.gt_get_stats.argtypes = [c_void_p, POINTER(GTStats)]
_lib.gt_get_stats.restype = None

_lib.gt_close.argtypes = [c_void_p]
_lib.gt_close.restype = None

_lib.gt_unlink.argtypes = []
_lib.gt_unlink.restype = None


class GroundTruthContext:
    """
    High-performance ground truth ingestion with shared memory.

    Uses direct memory pointers - NO JSON serialization overhead.
    Includes cryptographic attestation for data integrity.
    """

    def __init__(self, pub_key=None, create=False):
        """
        Initialize ground truth context.

        Args:
            pub_key: Optional Ed25519 public key (32 bytes) for attestation
            create: If True, create new shm; if False, attach to existing
        """
        if pub_key is not None:
            if len(pub_key) != 32:
                raise ValueError("Public key must be 32 bytes (Ed25519)")
            key_array = (c_uint8 * 32)(*pub_key)
            self._ctx = _lib.gt_init(key_array, ctypes.c_bool(create))
        else:
            self._ctx = _lib.gt_init(None, ctypes.c_bool(create))

        # Check if context pointer is NULL (0)
        # Note: ctypes returns None for NULL pointers
        if self._ctx is None or self._ctx == 0:
            import errno
            raise RuntimeError(f"Failed to initialize ground truth context (errno: {ctypes.get_errno()})")

    def ingest(self, data, signature=None):
        """
        Ingest ground truth data with optional attestation.

        Args:
            data: Raw bytes to ingest
            signature: Optional Ed25519 signature (64 bytes)

        Returns:
            Entry ID on success, 0 on error
        """
        if not isinstance(data, bytes):
            data = data.encode('utf-8')

        data_ptr = ctypes.create_string_buffer(data)

        if signature is not None:
            if len(signature) != GT_SIGNATURE_SIZE:
                raise ValueError(f"Signature must be {GT_SIGNATURE_SIZE} bytes")
            sig_array = (c_uint8 * GT_SIGNATURE_SIZE)(*signature)
            return _lib.gt_ingest(self._ctx, data_ptr, len(data), sig_array)
        else:
            return _lib.gt_ingest(self._ctx, data_ptr, len(data), None)

    def get_ptr(self, entry_id):
        """
        Get direct pointer to entry data (zero-copy access).

        Args:
            entry_id: Entry identifier

        Returns:
            bytes object with direct view into shared memory, or None
        """
        data_len = c_size_t()
        ptr = _lib.gt_get_ptr(self._ctx, entry_id, ctypes.byref(data_len))

        if not ptr:
            return None

        # Create bytes object from pointer (zero-copy view)
        return ctypes.string_at(ptr, data_len.value)

    def verify(self, entry_id):
        """
        Verify entry attestation.

        Args:
            entry_id: Entry identifier

        Returns:
            True if signature/hash is valid, False otherwise
        """
        return _lib.gt_verify(self._ctx, entry_id)

    def next_unverified(self):
        """
        Get next unverified entry ID.

        Returns:
            Entry ID, or 0 if none available
        """
        return _lib.gt_next_unverified(self._ctx)

    def get_stats(self):
        """
        Get statistics.

        Returns:
            Dict with stats
        """
        stats = GTStats()
        _lib.gt_get_stats(self._ctx, ctypes.byref(stats))

        return {
            'total_ingested': stats.total_ingested,
            'total_verified': stats.total_verified,
            'total_rejected': stats.total_rejected,
            'pending_count': stats.pending_count,
            'shm_size_bytes': stats.shm_size_bytes,
        }

    def close(self):
        """Close context and unmap shared memory."""
        if self._ctx:
            _lib.gt_close(self._ctx)
            self._ctx = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def __del__(self):
        self.close()

    @staticmethod
    def unlink():
        """Unlink/remove shared memory (for cleanup)."""
        _lib.gt_unlink()


# Example usage
if __name__ == "__main__":
    import time

    print("=== Genesis Q-Mem Ground Truth Demo ===")
    print("Using POINTERS, not JSON!\n")

    # Create new ground truth context
    print("[1] Creating shared memory context...")
    with GroundTruthContext(create=True) as gt:

        # Ingest some ground truth data
        print("[2] Ingesting ground truth data...")
        entry1 = gt.ingest(b"The capital of France is Paris")
        entry2 = gt.ingest(b"Water boils at 100C at sea level")
        entry3 = gt.ingest(b"Speed of light is 299792458 m/s")

        print(f"    Ingested entry IDs: {entry1}, {entry2}, {entry3}")

        # Direct pointer access (zero-copy!)
        print("\n[3] Reading via direct pointers (zero-copy)...")
        data1 = gt.get_ptr(entry1)
        data2 = gt.get_ptr(entry2)
        data3 = gt.get_ptr(entry3)

        print(f"    Entry {entry1}: {data1.decode()}")
        print(f"    Entry {entry2}: {data2.decode()}")
        print(f"    Entry {entry3}: {data3.decode()}")

        # Verify attestations
        print("\n[4] Verifying cryptographic attestations...")
        for entry_id in [entry1, entry2, entry3]:
            verified = gt.verify(entry_id)
            status = "✓ VALID" if verified else "✗ INVALID"
            print(f"    Entry {entry_id}: {status}")

        # Get stats
        print("\n[5] Statistics:")
        stats = gt.get_stats()
        for key, value in stats.items():
            print(f"    {key}: {value}")

        print("\n[6] Performance test...")
        start = time.time()
        for i in range(1000):
            eid = gt.ingest(f"Test data {i}".encode())
            data = gt.get_ptr(eid)  # Zero-copy read
        elapsed = time.time() - start

        print(f"    1000 ingest+read operations: {elapsed:.3f}s")
        print(f"    Throughput: {1000/elapsed:.0f} ops/sec")

        print("\n=== Ground Truth System Ready ===")
