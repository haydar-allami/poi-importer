import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable, Optional

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from pois.models import PointOfInterest

try:
	# Optional: lxml provides robust XML parsing with recover
	import lxml.etree as LET  # type: ignore
	_HAS_LXML = True
except Exception:
	_HAS_LXML = False


def parse_ratings(value) -> list[float]:
	if value is None:
		return []
	if isinstance(value, list):
		return [float(v) for v in value if _is_number(v)]
	if isinstance(value, (int, float)):
		return [float(value)]
	text = str(value)
	numbers = re.findall(r"[-+]?[0-9]*\.?[0-9]+", text)
	return [float(n) for n in numbers]


def average(values: Iterable[float]) -> Optional[float]:
	vals = list(values)
	if not vals:
		return None
	return round(sum(vals) / len(vals), 2)


def _text(node) -> str:
	if node is None or getattr(node, "text", None) is None:
		return ""
	return str(node.text).strip()


# XML 1.0 valid chars (roughly). Remove control chars except \t, \n, \r, and keep BMP visible chars.
_INVALID_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]")
# Replace bare ampersands that are not part of an entity with &amp;
_BARE_AMP_RE = re.compile(r"&(?!#\d+;|#x[0-9a-fA-F]+;|[A-Za-z]+;)")

def sanitize_xml(text: str) -> str:
	if not text:
		return text
	clean = _INVALID_XML_CHARS_RE.sub("", text)
	clean = _BARE_AMP_RE.sub("&amp;", clean)
	return clean


class Command(BaseCommand):
	help = "Import PoIs from CSV, JSON, or XML files"

	def add_arguments(self, parser):
		parser.add_argument("files", nargs="+", help="Paths to CSV/JSON/XML files to import")

	def handle(self, *args, **options):
		file_paths = [Path(f) for f in options["files"]]
		missing = [str(p) for p in file_paths if not p.exists()]
		if missing:
			raise CommandError(f"Files not found: {', '.join(missing)}")

		created = 0
		updated = 0
		with transaction.atomic():
			for path in file_paths:
				ext = path.suffix.lower()
				if ext := ext_from_suffix(ext):
					c, u = self._import_file(path, ext)
					created += c
					updated += u
				else:
					raise CommandError(f"Unsupported file type: {path}")

		self.stdout.write(self.style.SUCCESS(f"Imported {created} created, {updated} updated"))

	def _import_file(self, path: Path, ext: str) -> tuple[int, int]:
		if ext == "csv":
			return self._import_csv(path)
		if ext == "json":
			return self._import_json(path)
		if ext == "xml":
			return self._import_xml(path)
		raise CommandError(f"Unsupported file type: {path}")

	def _upsert_poi(self, *, source: str, external_id: str, name: str, category: str,
					 latitude: Optional[float], longitude: Optional[float], description: str,
					 ratings) -> tuple[bool, PointOfInterest]:
		rating_vals = parse_ratings(ratings)
		avg = average(rating_vals)
		obj, created = PointOfInterest.objects.update_or_create(
			defaults={
				"name": name,
				"category": category,
				"latitude": latitude,
				"longitude": longitude,
				"description": description or "",
				"average_rating": avg,
			},
			external_id=external_id,
			source=source,
		)
		return created, obj

	def _import_csv(self, path: Path) -> tuple[int, int]:
		created = 0
		updated = 0
		with path.open("r", encoding="utf-8") as f:
			reader = csv.DictReader(f)
			for row in reader:
				created_flag, _ = self._upsert_poi(
					source="csv",
					external_id=str(row.get("poi_id", "")).strip(),
					name=str(row.get("poi_name", "")).strip(),
					category=str(row.get("poi_category", "")).strip(),
					latitude=_to_float(row.get("poi_latitude")),
					longitude=_to_float(row.get("poi_longitude")),
					description="",
					ratings=row.get("poi_ratings"),
				)
				if created_flag:
					created += 1
				else:
					updated += 1
		return created, updated

	def _import_json(self, path: Path) -> tuple[int, int]:
		created = 0
		updated = 0
		with path.open("r", encoding="utf-8") as f:
			data = json.load(f)
			items = data if isinstance(data, list) else data.get("items") or data.get("data") or []
			for item in items:
				coords = item.get("coordinates")
				lat, lon = None, None
				if isinstance(coords, dict):
					lat = _to_float(coords.get("latitude"))
					lon = _to_float(coords.get("longitude"))
				elif isinstance(coords, list) and len(coords) >= 2:
					lat = _to_float(coords[0])
					lon = _to_float(coords[1])
				created_flag, _ = self._upsert_poi(
					source="json",
					external_id=str(item.get("id", "")).strip(),
					name=str(item.get("name", "")).strip(),
					category=str(item.get("category", "")).strip(),
					latitude=lat,
					longitude=lon,
					description=str(item.get("description", "")),
					ratings=item.get("ratings"),
				)
				if created_flag:
					created += 1
				else:
					updated += 1
		return created, updated

	def _import_xml(self, path: Path) -> tuple[int, int]:
		created = 0
		updated = 0
		root = None
		if _HAS_LXML:
			try:
				parser = LET.XMLParser(recover=True)
				tree = LET.parse(str(path), parser)
				root = tree.getroot()
			except Exception:
				root = None
		if root is None:
			# Fallback to ElementTree with content sanitization
			try:
				with path.open("rb") as fb:
					content = fb.read()
				text = content.decode("utf-8", errors="ignore")
				text = sanitize_xml(text)
				root = ET.fromstring(text)
			except Exception as e:
				raise CommandError(f"Failed to parse XML: {path} ({e})")
		records = list(getattr(root, "iter", lambda tag=None: [])("DATA_RECORD"))
		if not records:
			records = list(root)
		for elem in records:
			external_id = _text(elem.find("pid"))
			name = _text(elem.find("pname"))
			category = _text(elem.find("pcategory"))
			lat = _to_float(_text(elem.find("platitude")))
			lon = _to_float(_text(elem.find("plongitude")))
			ratings = _text(elem.find("pratings"))
			if not external_id and not name:
				continue
			created_flag, _ = self._upsert_poi(
				source="xml",
				external_id=external_id,
				name=name,
				category=category,
				latitude=lat,
				longitude=lon,
				description="",
				ratings=ratings,
			)
			if created_flag:
				created += 1
			else:
				updated += 1
		return created, updated


def _is_number(v) -> bool:
	try:
		float(v)
		return True
	except Exception:
		return False


def _to_float(v) -> Optional[float]:
	if v is None or v == "":
		return None
	try:
		return float(v)
	except Exception:
		return None


def ext_from_suffix(suffix: str) -> Optional[str]:
	s = suffix.lstrip(".")
	if s in {"csv", "json", "xml"}:
		return s
	return None


