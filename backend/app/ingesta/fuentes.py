"""Fuentes de la base de conocimiento: carpeta de Google Drive o carpeta local.

Drive se lee con su API REST usando una cuenta de servicio de Google Cloud. La cuenta solo
ve lo que se comparte con su correo: basta compartirle la carpeta como «Lector». El permiso
solicitado es drive.readonly: la aplicación nunca escribe en Drive.
"""

import hashlib
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx
import jwt

from ..config import Settings
from .extractores import EXTENSIONES_ANTIGUAS, EXTENSIONES_SOPORTADAS, extension

API = "https://www.googleapis.com/drive/v3/files"
TOKEN_URL = "https://oauth2.googleapis.com/token"
PERMISO = "https://www.googleapis.com/auth/drive.readonly"
CARPETA = "application/vnd.google-apps.folder"
# Los archivos nativos de Google no se descargan: se exportan al formato de Office equivalente
_OFFICE = "application/vnd.openxmlformats-officedocument"
EXPORTAR = {
    "application/vnd.google-apps.document": (".docx", f"{_OFFICE}.wordprocessingml.document"),
    "application/vnd.google-apps.spreadsheet": (".xlsx", f"{_OFFICE}.spreadsheetml.sheet"),
    "application/vnd.google-apps.presentation": (".pptx", f"{_OFFICE}.presentationml.presentation"),
}


class ErrorFuente(RuntimeError):
    """No se pudo leer la fuente (credenciales, ruta o red)."""


@dataclass
class ArchivoFuente:
    id_externo: str
    nombre: str
    ruta: str
    url: str | None
    version: str  # hash MD5 o fecha de cambio (Drive) o hash SHA-256 (local)
    modificado_en: datetime | None


def _relevante(nombre: str) -> bool:
    ext = extension(nombre)
    return ext in EXTENSIONES_SOPORTADAS or ext in EXTENSIONES_ANTIGUAS


class FuenteLocal:
    """Carpeta del disco. Se usa en desarrollo con base_conocimiento_demo/."""

    nombre = "local"

    def __init__(self, carpeta: str) -> None:
        self.carpeta = Path(carpeta).resolve()

    @property
    def origen(self) -> str:
        return str(self.carpeta)

    def listar(self) -> list[ArchivoFuente]:
        if not self.carpeta.is_dir():
            raise ErrorFuente(f"No existe la carpeta {self.carpeta}")
        archivos = []
        for ruta in sorted(self.carpeta.rglob("*")):
            if not ruta.is_file() or ruta.name.startswith(("~$", ".")) or not _relevante(ruta.name):
                continue
            relativa = ruta.relative_to(self.carpeta).as_posix()
            archivos.append(
                ArchivoFuente(
                    id_externo=relativa,
                    nombre=ruta.name,
                    ruta=relativa,
                    url=None,
                    version=hashlib.sha256(ruta.read_bytes()).hexdigest(),
                    modificado_en=datetime.fromtimestamp(ruta.stat().st_mtime),
                )
            )
        return archivos

    def descargar(self, archivo: ArchivoFuente) -> bytes:
        return (self.carpeta / archivo.ruta).read_bytes()


def id_carpeta(valor: str) -> str:
    """Acepta el id de la carpeta o el enlace completo copiado de Drive."""
    m = re.search(r"/folders/([\w-]+)", valor)
    return m.group(1) if m else valor.strip()


def leer_credenciales(valor: str) -> dict:
    """GOOGLE_CREDENCIALES: el JSON de la cuenta de servicio o la ruta del archivo."""
    if not valor.strip():
        raise ErrorFuente("Falta GOOGLE_CREDENCIALES (JSON de la cuenta de servicio)")
    try:
        contenido = valor if valor.lstrip().startswith("{") else Path(valor).read_text(encoding="utf-8")
        datos = json.loads(contenido)
        return {"client_email": datos["client_email"], "private_key": datos["private_key"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # Sin el detalle original: podría mostrar parte de la clave en pantalla
        raise ErrorFuente("GOOGLE_CREDENCIALES no es un JSON válido de cuenta de servicio") from exc


class FuenteDrive:
    """Carpeta de Google Drive (Mi unidad o unidad compartida), con sus subcarpetas."""

    nombre = "drive"

    def __init__(self, settings: Settings, transporte: httpx.BaseTransport | None = None) -> None:
        self.carpeta = id_carpeta(settings.drive_carpeta)
        if not self.carpeta:
            raise ErrorFuente("Falta DRIVE_CARPETA (id o enlace de la carpeta de Google Drive)")
        self._credenciales = leer_credenciales(settings.google_credenciales)
        self._cliente = httpx.Client(transport=transporte, timeout=60.0, follow_redirects=True)
        self._token: str | None = None
        self._exportar: dict[str, str] = {}  # id del archivo nativo -> formato al que se exporta

    @property
    def origen(self) -> str:
        return f"https://drive.google.com/drive/folders/{self.carpeta}"

    # --- Autenticación y llamadas ---

    def _obtener_token(self) -> str:
        if self._token is None:
            ahora = int(time.time())
            try:
                firma = jwt.encode(
                    {
                        "iss": self._credenciales["client_email"], "scope": PERMISO,
                        "aud": TOKEN_URL, "iat": ahora, "exp": ahora + 3600,
                    },
                    self._credenciales["private_key"],
                    algorithm="RS256",
                )
            except Exception as exc:
                raise ErrorFuente("La clave privada de GOOGLE_CREDENCIALES no es válida") from exc
            r = self._cliente.post(
                TOKEN_URL,
                data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": firma},
            )
            if r.status_code != 200:
                raise ErrorFuente(f"Google rechazó la cuenta de servicio ({r.status_code})")
            self._token = r.json()["access_token"]
        return self._token

    def _get(self, url: str, **params) -> httpx.Response:
        r = self._cliente.get(
            url,
            params={**params, "supportsAllDrives": "true"},
            headers={"Authorization": f"Bearer {self._obtener_token()}"},
        )
        if r.status_code == 404:
            raise ErrorFuente(
                "Drive no encuentra la carpeta o el archivo. Compártelo como Lector con "
                + self._credenciales["client_email"]
            )
        if r.status_code in (401, 403):
            try:
                motivo = r.json()["error"]["message"]
            except (ValueError, KeyError, TypeError):
                motivo = "sin detalle"
            raise ErrorFuente(f"Drive rechazó la lectura ({r.status_code}): {motivo}")
        r.raise_for_status()
        return r

    def _hijos(self, carpeta: str):
        pagina: dict = {}
        while True:
            datos = self._get(
                API,
                q=f"'{carpeta}' in parents and trashed = false",
                fields="nextPageToken,files(id,name,mimeType,md5Checksum,modifiedTime,webViewLink)",
                pageSize="1000",
                includeItemsFromAllDrives="true",
                **pagina,
            ).json()
            yield from datos.get("files", [])
            if not datos.get("nextPageToken"):
                return
            pagina = {"pageToken": datos["nextPageToken"]}

    # --- Interfaz de fuente ---

    def listar(self) -> list[ArchivoFuente]:
        # Se comprueba primero la carpeta: si no hay acceso, la sincronización debe fallar en
        # vez de recibir una lista vacía y retirar todos los documentos.
        raiz = self._get(f"{API}/{self.carpeta}", fields="id,mimeType,trashed").json()
        if raiz.get("mimeType") != CARPETA or raiz.get("trashed"):
            raise ErrorFuente("DRIVE_CARPETA no es una carpeta de Drive o está en la papelera")

        archivos: list[ArchivoFuente] = []
        pendientes, vistas = [(self.carpeta, "")], {self.carpeta}
        while pendientes:
            carpeta, ruta_padre = pendientes.pop()
            for item in self._hijos(carpeta):
                nombre, tipo = item["name"], item.get("mimeType", "")
                if tipo == CARPETA:
                    if item["id"] not in vistas:
                        vistas.add(item["id"])
                        pendientes.append((item["id"], f"{ruta_padre}{nombre}/"))
                    continue
                if tipo in EXPORTAR:
                    sufijo, formato = EXPORTAR[tipo]
                    self._exportar[item["id"]] = formato
                    nombre = nombre if extension(nombre) == sufijo else nombre + sufijo
                if nombre.startswith("~$") or not _relevante(nombre):
                    continue
                modificado = item.get("modifiedTime")
                archivos.append(
                    ArchivoFuente(
                        id_externo=item["id"],
                        nombre=nombre,
                        ruta=f"{ruta_padre}{nombre}",
                        url=item.get("webViewLink"),
                        version=item.get("md5Checksum") or modificado or "",
                        modificado_en=(
                            datetime.fromisoformat(modificado.replace("Z", "+00:00")).replace(tzinfo=None)
                            if modificado
                            else None
                        ),
                    )
                )
        return archivos

    def descargar(self, archivo: ArchivoFuente) -> bytes:
        url = f"{API}/{archivo.id_externo}"
        if archivo.id_externo in self._exportar:
            return self._get(f"{url}/export", mimeType=self._exportar[archivo.id_externo]).content
        return self._get(url, alt="media").content


def crear_fuente(settings: Settings):
    if settings.fuente_conocimiento == "drive":
        return FuenteDrive(settings)
    if settings.fuente_conocimiento == "local":
        return FuenteLocal(settings.carpeta_conocimiento_local)
    raise ErrorFuente(f"FUENTE_CONOCIMIENTO no válida: {settings.fuente_conocimiento} (usa drive o local)")
