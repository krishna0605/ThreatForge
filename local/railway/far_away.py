"""Puts the database and the models behind https, and as far away as they are for the real backend.

It listens on port 443 under both names, waits as long as the way there and back takes, and passes
everything on unchanged. The certificate is made at the start and trusted only by this test.
"""
import asyncio
import datetime
import ssl
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

# Name: where it really is, and the seconds one way from Singapore takes (Mumbai, North America)
PLACES = {'database.test': ('gateway', 80, 0.030), 'models.test': ('ml', 7860, 0.110)}
FOLDER = Path('/certificate')


def make_certificate() -> ssl.SSLContext:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'ThreatForge local test')])
    today = datetime.datetime.now(datetime.timezone.utc)
    certificate = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(today - datetime.timedelta(days=1)).not_valid_after(today + datetime.timedelta(days=30))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(place) for place in PLACES]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256()))
    (FOLDER / 'key.pem').write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    (FOLDER / 'certificate.pem').write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(FOLDER / 'certificate.pem', FOLDER / 'key.pem')
    return context


async def carry(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, delay: float):
    """Pass everything on, each piece `delay` seconds after it came, however many are on the way."""
    clock, under_way = asyncio.get_running_loop().time, asyncio.Queue()

    async def deliver():
        while True:
            due, data = await under_way.get()
            await asyncio.sleep(max(0, due - clock()))
            if not data:
                break
            writer.write(data)
            await writer.drain()
        writer.close()

    delivery = asyncio.create_task(deliver())
    try:
        while data := await reader.read(65536):
            under_way.put_nowait((clock() + delay, data))
    except (ConnectionError, ssl.SSLError):
        pass
    under_way.put_nowait((clock() + delay, b''))
    await asyncio.gather(delivery, return_exceptions=True)


async def main():
    chosen = {}
    context = make_certificate()
    context.sni_callback = lambda connection, name, _: chosen.update({id(connection): name})

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        host, port, delay = PLACES[chosen.pop(id(writer.get_extra_info('ssl_object')._sslobj.owner))]
        await asyncio.sleep(delay * 4)  # a new connection goes there and back twice before it is ready
        there = await asyncio.open_connection(host, port)
        await asyncio.gather(carry(reader, there[1], delay), carry(there[0], writer, delay))

    server = await asyncio.start_server(serve, '0.0.0.0', 443, ssl=context)
    print('ready', flush=True)
    await server.serve_forever()


asyncio.run(main())
