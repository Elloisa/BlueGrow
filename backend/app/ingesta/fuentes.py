"""Fuentes de la base de conocimiento: carpeta de SharePoint o carpeta local.

SharePoint se lee con Microsoft Graph usando una aplicación registrada en Microsoft
Entra ID (flujo client credentials) con el permiso de aplicación Sites.Selected, limitado
al sitio de la base de conocimiento. La aplicación solo lee: nunca escribe en SharePoint.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx

from ..config import Settings
from .extractores import EXTENSIONES_ANTIGUAS, EXTENSIONES_SOPORTADAS, extension

GRAPH = "https://graph.microsoft.com/v1.0"


class ErrorFuente(RuntimeError):
    """No se pudo leer la fuente (credenciales, ruta o red)."""


@dataclass
class ArchivoFuente:
    id_externo: str
    nombre: str
    ruta: str
    url: str | None
    version: str  # eTag (SharePoint) o hash SHA-256 (local)
    modificado_en: datetime | None


def _relevante(nombre: str) -> bool:
    ext = extension(nombre)
    return ext in EXTENSIONES_SOPORTADAS or ext in EXTENSIONES_ANTIGUAS


class FuenteLocal:
    """Carpeta del disco. Se usa en desarrollo con los archivos sintéticos."""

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


class FuenteSharePoint:
    """Carpeta de una biblioteca de SharePoint, leída con Microsoft Graph."""

    nombre = "sharepoint"

    def __init__(self, settings: Settings, transporte: httpx.BaseTransport | None = None) -> None:
        faltantes = [
            nombre
            for nombre, valor in {
                "SHAREPOINT_TENANT_ID": settings.sharepoint_tenant_id,
                "SHAREPOINT_CLIENT_ID": settings.sharepoint_client_id,
                "SHAREPOINT_CLIENT_SECRET": settings.sharepoint_client_secret,
            }.items()
            if not valor
        ]
        if faltantes:
            raise ErrorFuente(f"Faltan credenciales de SharePoint: {', '.join(faltantes)}")
        self.s = settings
        self._cliente = httpx.Client(transport=transporte, timeout=60.0, follow_redirects=True)
        self._token: str | None = None
        self._drive_id: str | None = None

    @property
    def origen(self) -> str:
        return f"{self.s.sharepoint_sitio.rstrip('/')}/{self.s.sharepoint_biblioteca}/{self.s.sharepoint_carpeta}"

    # --- Autenticación y llamadas ---

    def _obtener_token(self) -> str:
        if self._token is None:
            r = self._cliente.post(
                f"https://login.microsoftonline.com/{self.s.sharepoint_tenant_id}/oauth2/v2.0/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.s.sharepoint_client_id,
                    "client_secret": self.s.sharepoint_client_secret,
                    "scope": "https://graph.microsoft.com/.default",
                },
            )
            if r.status_code != 200:
                raise ErrorFuente(f"No se pudo autenticar en Microsoft Entra ID ({r.status_code})")
            self._token = r.json()["access_token"]
        return self._token

    def _get(self, url: str) -> httpx.Response:
        r = self._cliente.get(url, headers={"Authorization": f"Bearer {self._obtener_token()}"})
        if r.status_code == 404:
            raise ErrorFuente(f"No se encontró el recurso en SharePoint: {url}")
        if r.status_code in (401, 403):
            raise ErrorFuente("Sin permiso para leer el sitio. Revisa el permiso Sites.Selected")
        r.raise_for_status()
        return r

    def _drive(self) -> str:
        if self._drive_id is None:
            sitio = urlparse(self.s.sharepoint_sitio)
            id_sitio = self._get(f"{GRAPH}/sites/{sitio.hostname}:{sitio.path.rstrip('/')}").json()["id"]
            bibliotecas = self._get(f"{GRAPH}/sites/{id_sitio}/drives").json().get("value", [])
            buscada = self.s.sharepoint_biblioteca.strip().lower()
            for drive in bibliotecas:
                web = (drive.get("webUrl") or "").rstrip("/").lower()
                if drive.get("name", "").lower() == buscada or web.endswith("/" + quote(buscada)):
                    self._drive_id = drive["id"]
                    break
            else:
                nombres = ", ".join(d.get("name", "") for d in bibliotecas)
                raise ErrorFuente(f"No existe la biblioteca '{self.s.sharepoint_biblioteca}'. Disponibles: {nombres}")
        return self._drive_id

    def _hijos(self, url: str):
        while url:
            datos = self._get(url).json()
            yield from datos.get("value", [])
            url = datos.get("@odata.nextLink")

    # --- Interfaz de fuente ---

    def listar(self) -> list[ArchivoFuente]:
        drive = self._drive()
        carpeta = self.s.sharepoint_carpeta.strip("/")
        campos = "$select=id,name,eTag,lastModifiedDateTime,webUrl,file,folder&$top=200"
        inicio = (
            f"{GRAPH}/drives/{drive}/root:/{quote(carpeta)}:/children?{campos}"
            if carpeta
            else f"{GRAPH}/drives/{drive}/root/children?{campos}"
        )
        archivos: list[ArchivoFuente] = []
        pendientes = [(inicio, carpeta)]
        while pendientes:
            url, ruta_padre = pendientes.pop()
            for item in self._hijos(url):
                ruta = f"{ruta_padre}/{item['name']}".strip("/")
                if "folder" in item:  # recorre subcarpetas
                    pendientes.append((f"{GRAPH}/drives/{drive}/items/{item['id']}/children?{campos}", ruta))
                elif "file" in item and _relevante(item["name"]):
                    modificado = item.get("lastModifiedDateTime")
                    archivos.append(
                        ArchivoFuente(
                            id_externo=item["id"],
                            nombre=item["name"],
                            ruta=ruta,
                            url=item.get("webUrl"),
                            version=item.get("eTag") or modificado or "",
                            modificado_en=(
                                datetime.fromisoformat(modificado.replace("Z", "+00:00")).replace(tzinfo=None)
                                if modificado
                                else None
                            ),
                        )
                    )
        return archivos

    def descargar(self, archivo: ArchivoFuente) -> bytes:
        return self._get(f"{GRAPH}/drives/{self._drive()}/items/{archivo.id_externo}/content").content


def crear_fuente(settings: Settings):
    if settings.fuente_conocimiento == "sharepoint":
        return FuenteSharePoint(settings)
    if settings.fuente_conocimiento == "local":
        return FuenteLocal(settings.carpeta_conocimiento_local)
    raise ErrorFuente(f"FUENTE_CONOCIMIENTO no válida: {settings.fuente_conocimiento}")
