"""Gera um certificado HTTPS AUTOASSINADO para usar a loja em https://localhost (Etapa 11).

    python -m scripts.gerar_certificado

O navegador mostra um aviso ("conexão não é particular") porque o certificado não foi emitido
por uma autoridade: é normal no uso local — clique em "Avançado" > "Continuar". Para clientes
reais na internet use um certificado válido (ex.: Cloudflare Tunnel já entrega HTTPS — P-02).
Os arquivos ficam em dados/certificados/ (fora do Git).
"""

import ipaddress
import sys
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.nucleo.config import RAIZ_PROJETO

PASTA = RAIZ_PROJETO / "dados" / "certificados"
VALIDADE_DIAS = 825  # limite aceito pelos navegadores para certificados de servidor


def main() -> int:
    PASTA.mkdir(parents=True, exist_ok=True)
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Elicibelts (local)"),
        ]
    )
    agora = datetime.now(UTC)
    certificado = (
        x509.CertificateBuilder()
        .subject_name(nome)
        .issuer_name(nome)
        .public_key(chave.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(agora - timedelta(minutes=5))
        .not_valid_after(agora + timedelta(days=VALIDADE_DIAS))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .sign(chave, hashes.SHA256())
    )
    (PASTA / "localhost-chave.pem").write_bytes(
        chave.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    (PASTA / "localhost-certificado.pem").write_bytes(
        certificado.public_bytes(serialization.Encoding.PEM)
    )
    print(f"Certificado gerado em {PASTA} (válido por {VALIDADE_DIAS} dias).")
    print(r"Abra a loja com HTTPS: .\scripts\iniciar.ps1 -Modo producao -Https")
    return 0


if __name__ == "__main__":
    sys.exit(main())
