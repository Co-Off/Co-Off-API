#!/usr/bin/env python3
"""Envia ao Cloudinary as imagens do catálogo (dump.json) que estão em media/images/.

O dump.json guarda só o nome de cada arquivo (images/<uuid>.png); os arquivos em si ficam no
Cloudinary. Numa conta nova elas não existem, e os produtos aparecem sem imagem. Este script
envia cada arquivo com o identificador que a API vai procurar (media/images/<uuid>).

Uso (na raiz do projeto, com a CLOUDINARY_URL da conta de destino):

    python scripts/enviar_imagens_cloudinary.py --simular    # só lista o que seria enviado
    python scripts/enviar_imagens_cloudinary.py              # envia
    python scripts/enviar_imagens_cloudinary.py --conferir   # confere se as URLs públicas respondem

Rode o --conferir só DEPOIS do envio: pedir a URL de um arquivo que ainda não existe faz a CDN guardar o 404.

A CLOUDINARY_URL é lida do ambiente ou do .env (formato cloudinary://<api_key>:<api_secret>@<cloud_name>).
O segredo nunca é impresso.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
DUMP = RAIZ / "dump.json"
PASTA_MEDIA = RAIZ / "media"


def arquivos_do_catalogo():
    dados = json.loads(DUMP.read_text(encoding="utf-8"))
    return [item["fields"]["file"] for item in dados if item["model"] == "uploader.image"]


def identificador(nome):
    """images/<uuid>.png -> media/images/<uuid> (é assim que a API monta a URL)."""
    return "media/" + os.path.splitext(nome)[0]


def url_publica(nome):
    # Mesma construção do django-cloudinary-storage: prefixo "media/" + nome do arquivo.
    return cloudinary.CloudinaryResource("media/" + nome, default_resource_type="image").url


def configurar():
    load_dotenv(RAIZ / ".env")
    if not os.getenv("CLOUDINARY_URL"):
        sys.exit("Defina a CLOUDINARY_URL (no ambiente ou no .env) com a conta de destino.")
    configuracao = cloudinary.config(secure=True, force_version=False)  # igual à API: https e sem /v1/
    if not configuracao.cloud_name:
        sys.exit("A CLOUDINARY_URL é inválida. O formato é cloudinary://<api_key>:<api_secret>@<cloud_name>.")
    return configuracao


def enviar(nomes, simular):
    faltando, falhas = [], 0
    for indice, nome in enumerate(nomes, 1):
        arquivo = PASTA_MEDIA / nome
        if not arquivo.is_file():
            faltando.append(nome)
            print(f"[{indice:02d}/{len(nomes)}] AUSENTE   {nome}")
            continue
        if simular:
            print(f"[{indice:02d}/{len(nomes)}] enviaria  {nome} -> {identificador(nome)}")
            continue
        try:
            cloudinary.uploader.upload(
                str(arquivo),
                public_id=identificador(nome),
                resource_type="image",
                overwrite=True,
                invalidate=True,  # limpa a CDN: um 404 de uma conferência anterior não fica em cache
                unique_filename=False,
                tags="media",
            )
            print(f"[{indice:02d}/{len(nomes)}] enviado   {nome}")
        except Exception as erro:  # noqa: BLE001 - mostra o motivo e segue com os demais
            falhas += 1
            print(f"[{indice:02d}/{len(nomes)}] FALHOU    {nome}: {erro}")
    return faltando, falhas


def conferir(nomes):
    ruins = 0
    for nome in nomes:
        requisicao = urllib.request.Request(url_publica(nome), method="HEAD")
        try:
            with urllib.request.urlopen(requisicao, timeout=20) as resposta:
                status = resposta.status
        except urllib.error.HTTPError as erro:
            status = erro.code
        except urllib.error.URLError as erro:
            status = f"erro de rede ({erro.reason})"
        if status != 200:
            ruins += 1
        print(f"{'OK     ' if status == 200 else 'FALTA  '} {status}  {nome}")
    return ruins


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--simular", action="store_true", help="só lista o que seria enviado")
    parser.add_argument("--conferir", action="store_true", help="confere se as URLs públicas respondem 200")
    argumentos = parser.parse_args()

    configuracao = configurar()
    nomes = arquivos_do_catalogo()
    print(f"Conta de destino: {configuracao.cloud_name} | imagens no catálogo: {len(nomes)}")

    if argumentos.conferir:
        ruins = conferir(nomes)
        print(f"\n{len(nomes) - ruins} de {len(nomes)} imagens respondem 200.")
        sys.exit(1 if ruins else 0)

    faltando, falhas = enviar(nomes, argumentos.simular)
    if argumentos.simular:
        print(f"\nSimulação: {len(nomes) - len(faltando)} arquivos prontos, {len(faltando)} ausentes em {PASTA_MEDIA}.")
        sys.exit(1 if faltando else 0)
    print(f"\nEnviadas: {len(nomes) - len(faltando) - falhas} | ausentes: {len(faltando)} | falhas: {falhas}.")
    print("Confira com: python scripts/enviar_imagens_cloudinary.py --conferir")
    sys.exit(1 if (faltando or falhas) else 0)


if __name__ == "__main__":
    main()
