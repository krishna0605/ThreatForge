rule known_packer_upx
{
    meta:
        author = "ThreatForge"
        description = "The program is packed with UPX, which hides its code until it runs"
        severity = "medium"
        category = "packer"

    strings:
        $section = "UPX0" ascii
        $marker = "UPX!" ascii

    condition:
        uint16(0) == 0x5A4D and $section in (0..4096) and $marker
}
