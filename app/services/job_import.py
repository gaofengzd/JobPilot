"""Read bounded public job data and recognize screenshots locally."""

import json
import logging
import re
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from io import BytesIO
from threading import Lock
from urllib.parse import urlsplit

import httpx

from app.core.logging import log_event
from app.schemas.library import JobDraft

logger = logging.getLogger("jobpilot")

GREENHOUSE_HOSTS = {"boards.greenhouse.io", "job-boards.greenhouse.io"}
LEVER_HOSTS = {"jobs.lever.co", "jobs.eu.lever.co"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGES = 5


class ImportProblem(ValueError):
    pass


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif not self.hidden and tag in {"br", "p", "li", "div", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1
        elif not self.hidden and tag in {"p", "li", "div", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_text(content: str, *, unescape_html: bool = False) -> str:
    reader = PlainHTML()
    reader.feed(unescape(content) if unescape_html else content)
    reader.close()
    return "\n".join(
        " ".join(line.split()) for line in "".join(reader.parts).splitlines() if line.strip()
    )


@dataclass(frozen=True)
class BoardLink:
    host: str
    board: str
    posting: str | None

    @property
    def greenhouse(self):
        return self.host in GREENHOUSE_HOSTS

    @property
    def endpoint(self):
        if self.greenhouse:
            return f"https://boards-api.greenhouse.io/v1/boards/{self.board}/jobs"
        host = "api.eu.lever.co" if self.host == "jobs.eu.lever.co" else "api.lever.co"
        return f"https://{host}/v0/postings/{self.board}"

    def source(self, posting: str):
        if self.greenhouse:
            return f"https://job-boards.greenhouse.io/{self.board}/jobs/{posting}"
        return f"https://{self.host}/{self.board}/{posting}"


def parse_link(url: str) -> BoardLink:
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        parts = parsed.path.strip("/").split("/")
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
        ):
            raise ValueError
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", parts[0]):
            raise ValueError
        if host in GREENHOUSE_HOSTS:
            if len(parts) == 1:
                return BoardLink(host, parts[0], None)
            if len(parts) == 3 and parts[1] == "jobs" and re.fullmatch(r"[0-9]{1,20}", parts[2]):
                return BoardLink(host, parts[0], parts[2])
        if host in LEVER_HOSTS:
            if len(parts) == 1:
                return BoardLink(host, parts[0], None)
            if (
                len(parts) in (2, 3)
                and (len(parts) == 2 or parts[2] == "apply")
                and _lever_id(parts[1])
            ):
                return BoardLink(host, parts[0], parts[1].lower())
    except ValueError:
        pass
    raise ImportProblem("暂不支持此链接。可保存来源链接，并补贴正文或截图。")


def _lever_id(value):
    return re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", value)


def _get_json(client, endpoint, params):
    try:
        with client.stream("GET", endpoint, params=params) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > 4_000_000:
                    raise ImportProblem("招聘板响应过大，请粘贴岗位详情链接。")
                body.extend(chunk)
            return json.loads(body)
    except (httpx.HTTPError, ValueError) as exc:
        if isinstance(exc, ImportProblem):
            raise
        raise ImportProblem("读取公开招聘来源失败，请检查链接或改用正文／截图。") from None


def _location(value):
    return value if isinstance(value, str) else ""


def _metadata(link, item):
    if link.greenhouse:
        location = item.get("location") or {}
        return item.get("title"), item.get("company_name"), _location(location.get("name"))
    categories = item.get("categories") or {}
    return item.get("text"), None, _location(categories.get("location"))


def _text(link, item):
    if link.greenhouse:
        return html_text(item.get("content") or "", unescape_html=True)
    opening = item.get("descriptionPlain") or html_text(item.get("description") or "")
    parts = [opening]
    for group in item.get("lists") or []:
        if not isinstance(group, dict):
            continue
        parts.extend([group.get("text") or "", html_text(group.get("content") or "")])
    parts.append(item.get("additionalPlain") or html_text(item.get("additional") or ""))
    return "\n".join(part for part in parts if part.strip())


class PublicJobImporter:
    def __init__(self, transport=None):
        self.transport = transport

    def draft(self, url: str) -> JobDraft:
        link = parse_link(url)
        if link.posting is None:
            raise ImportProblem("这是招聘板链接，请用搜索功能选中具体岗位。")
        with self._client() as client:
            item = _get_json(client, f"{link.endpoint}/{link.posting}", {"mode": "json"})
        try:
            title, company, city = _metadata(link, item)
            body = _text(link, item)
            if not title or not body:
                raise ImportProblem("岗位正文不可用，请补贴文本或截图。")
            fields = [
                f"Title: {title}",
                f"Company: {company}" if company else "",
                f"Location: {city}" if city else "",
                body,
            ]
            return JobDraft(
                text="\n".join(x for x in fields if x),
                source=link.source(link.posting),
                title=title,
                company=company,
                city=city or None,
            )
        except (AttributeError, TypeError, ValueError) as exc:
            if isinstance(exc, ImportProblem):
                raise
            raise ImportProblem("招聘来源返回的内容无法识别，请手动导入。") from None

    def search(self, url: str, query: str):
        link = parse_link(url)
        params = {} if link.greenhouse else {"mode": "json", "limit": 100}
        with self._client() as client:
            data = _get_json(client, link.endpoint, params)
        items = data.get("jobs", []) if isinstance(data, dict) else data
        results = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            try:
                title, company, city = _metadata(link, item)
            except (AttributeError, TypeError, ValueError) as exc:
                log_event(
                    logger,
                    "library.search.item_skipped",
                    level=logging.WARNING,
                    node="library.import",
                    status="skipped",
                    error_type=type(exc).__name__,
                )
                continue
            identity = str(item.get("id") or "")
            valid_identity = (
                re.fullmatch(r"[0-9]{1,20}", identity) if link.greenhouse else _lever_id(identity)
            )
            if (
                title
                and valid_identity
                and all(
                    part.casefold() in f"{title} {company or ''} {city} {identity}".casefold()
                    for part in query.split()
                )
            ):
                results.append({"title": title, "city": city, "url": link.source(identity)})
            if len(results) >= 15:
                break
        return results

    def _client(self):
        return httpx.Client(
            transport=self.transport,
            timeout=8.0,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/json"},
        )


class ScreenshotOCR:
    def __init__(self):
        self.engine = None
        self.lock = Lock()

    def recognize(self, images: list[bytes]) -> str:
        from PIL import Image, ImageOps, UnidentifiedImageError

        text = []
        for data in images:
            if not data or len(data) > MAX_IMAGE_BYTES:
                raise ImportProblem("图片为空或单张超过 5 MB。")
            try:
                with Image.open(BytesIO(data)) as image:
                    if (
                        image.format not in {"PNG", "JPEG", "WEBP"}
                        or image.width * image.height > 16_000_000
                    ):
                        raise ImportProblem("仅支持 PNG、JPEG、WebP，每张不超过 1600 万像素。")
                    rgb = ImageOps.exif_transpose(image).convert("RGB")
                    output = BytesIO()
                    rgb.save(output, format="PNG")
            except (Image.DecompressionBombError, UnidentifiedImageError, OSError):
                raise ImportProblem("无法读取图片，请重新选择 PNG、JPEG 或 WebP。") from None
            text.append(self._infer(output.getvalue()))
        combined = "\n\n".join(part for part in text if part).strip()
        if not combined:
            raise ImportProblem("未识别到文字，请换清晰的截图或粘贴正文。")
        if len(combined) > 50_000:
            raise ImportProblem("识别文字超过岗位长度限制，请拆分后再导入。")
        return combined

    def _infer(self, data: bytes) -> str:
        with self.lock:
            if self.engine is None:
                from rapidocr_onnxruntime import RapidOCR

                self.engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
            rows, _ = self.engine(data)
        return "\n".join(row[1] for row in (rows or []) if isinstance(row[1], str))
