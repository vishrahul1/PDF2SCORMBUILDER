from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .models import PdfInfo


ADLCP_NS = "http://www.adlnet.org/xsd/adlcp_rootv1p2"
IMS_NS = "http://www.imsproject.org/xsd/imscp_rootv1p1p2"


class ManifestGenerator:
    def generate(self, package_dir: Path, pdf_info: PdfInfo) -> None:
        ET.register_namespace("", IMS_NS)
        ET.register_namespace("adlcp", ADLCP_NS)

        manifest = ET.Element(
            f"{{{IMS_NS}}}manifest",
            {
                "identifier": "MANIFEST-1",
                "version": "1.0",
            },
        )
        metadata = ET.SubElement(manifest, f"{{{IMS_NS}}}metadata")
        ET.SubElement(metadata, f"{{{IMS_NS}}}schema").text = "ADL SCORM"
        ET.SubElement(metadata, f"{{{IMS_NS}}}schemaversion").text = "1.2"

        organizations = ET.SubElement(manifest, f"{{{IMS_NS}}}organizations", {"default": "ORG-1"})
        organization = ET.SubElement(organizations, f"{{{IMS_NS}}}organization", {"identifier": "ORG-1"})
        ET.SubElement(organization, f"{{{IMS_NS}}}title").text = pdf_info.title
        item = ET.SubElement(organization, f"{{{IMS_NS}}}item", {"identifier": "ITEM-1", "identifierref": "RES-1"})
        ET.SubElement(item, f"{{{IMS_NS}}}title").text = pdf_info.title

        resources = ET.SubElement(manifest, f"{{{IMS_NS}}}resources")
        resource = ET.SubElement(
            resources,
            f"{{{IMS_NS}}}resource",
            {
                "identifier": "RES-1",
                "type": "webcontent",
                f"{{{ADLCP_NS}}}scormtype": "sco",
                "href": "index.html",
            },
        )

        for rel_path in _package_files(package_dir):
            if rel_path != "imsmanifest.xml":
                ET.SubElement(resource, f"{{{IMS_NS}}}file", {"href": rel_path})

        tree = ET.ElementTree(manifest)
        ET.indent(tree, space="  ")
        tree.write(package_dir / "imsmanifest.xml", encoding="utf-8", xml_declaration=True)


def _package_files(package_dir: Path) -> list[str]:
    files = []
    for path in sorted(package_dir.rglob("*")):
        if path.is_file():
            files.append(path.relative_to(package_dir).as_posix())
    return files
