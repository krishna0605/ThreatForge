rule suspicious_double_extension
{
    meta:
        author = "ThreatForge"
        description = "The archive holds a program that is named like a document"
        severity = "high"
        category = "suspicious"

    strings:
        $name = /\.(pdf|docx?|xlsx?|jpe?g|png|txt)\.(exe|scr|com|bat|cmd|js|vbs)/ ascii nocase

    condition:
        uint32(0) == 0x04034B50 and $name
}
