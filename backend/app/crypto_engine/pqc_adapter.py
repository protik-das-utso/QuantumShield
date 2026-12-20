import ssl
from typing import Any, Dict, List

import cryptography
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem


def get_pqc_library_capabilities() -> List[Dict[str, Any]]:
    """
    Reports genuine PQC algorithm support in the installed cryptography/OpenSSL stack.
    Never claims support for algorithms not backed by the installed library.
    """
    has_mldsa44 = hasattr(mldsa, "MLDSA44PrivateKey")
    has_mldsa65 = hasattr(mldsa, "MLDSA65PrivateKey")
    has_mldsa87 = hasattr(mldsa, "MLDSA87PrivateKey")
    has_mlkem512 = hasattr(mlkem, "MLKEM512PrivateKey")
    has_mlkem768 = hasattr(mlkem, "MLKEM768PrivateKey")
    has_mlkem1024 = hasattr(mlkem, "MLKEM1024PrivateKey")

    lib_info = f"cryptography {cryptography.__version__} ({ssl.OPENSSL_VERSION})"

    return [
        {
            "algorithm": "ML-DSA-44",
            "function": "digital_signature",
            "standard": "NIST FIPS 204",
            "supported": has_mldsa44,
            "backend": lib_info if has_mldsa44 else "Unavailable",
        },
        {
            "algorithm": "ML-DSA-65",
            "function": "digital_signature",
            "standard": "NIST FIPS 204",
            "supported": has_mldsa65,
            "backend": lib_info if has_mldsa65 else "Unavailable",
        },
        {
            "algorithm": "ML-DSA-87",
            "function": "digital_signature",
            "standard": "NIST FIPS 204",
            "supported": has_mldsa87,
            "backend": lib_info if has_mldsa87 else "Unavailable",
        },
        {
            "algorithm": "ML-KEM-512",
            "function": "key_establishment",
            "standard": "NIST FIPS 203",
            "supported": has_mlkem512,
            "backend": lib_info if has_mlkem512 else "Unavailable",
        },
        {
            "algorithm": "ML-KEM-768",
            "function": "key_establishment",
            "standard": "NIST FIPS 203",
            "supported": has_mlkem768,
            "backend": lib_info if has_mlkem768 else "Unavailable",
        },
        {
            "algorithm": "ML-KEM-1024",
            "function": "key_establishment",
            "standard": "NIST FIPS 203",
            "supported": has_mlkem1024,
            "backend": lib_info if has_mlkem1024 else "Unavailable",
        },
        {
            "algorithm": "SLH-DSA",
            "function": "digital_signature",
            "standard": "NIST FIPS 205",
            "supported": False,
            "backend": "Not available in cryptography 50.0.2 (adapter interface only)",
        },
        {
            "algorithm": "FN-DSA / FALCON",
            "function": "digital_signature",
            "standard": "Draft FIPS 206 (Not finalized)",
            "supported": False,
            "backend": "Not available (draft standard only)",
        },
    ]
