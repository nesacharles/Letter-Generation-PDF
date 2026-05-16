from typing import Dict

from lxml import etree


def parse_xml_to_dict(xml_string: str) -> Dict[str, str]:
    """Parse an XML payload into a flat {tag: text} dict.

    For nested XML the leaf-level element wins (so `<Address><Line1>..` becomes
    `Line1`). This matches how Word templates typically reference a flat set of
    placeholder names rather than full XPaths.
    """
    if not xml_string or not xml_string.strip():
        raise ValueError("xml_data is empty")

    parser = etree.XMLParser(recover=False, remove_blank_text=True)
    try:
        root = etree.fromstring(xml_string.encode("utf-8"), parser=parser)
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"Invalid XML payload: {exc}") from exc

    values: Dict[str, str] = {}
    for element in root.iter():
        tag = etree.QName(element).localname
        if tag is None:
            continue
        if len(element) == 0:
            text = (element.text or "").strip()
            values[tag] = text
        else:
            if tag not in values:
                values[tag] = ""
    return values
