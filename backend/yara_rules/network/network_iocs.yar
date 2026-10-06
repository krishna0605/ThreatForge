rule network_c2_beacon
{
    meta:
        author = "ThreatForge"
        description = "Contains a request that malware is known to send to its control server"
        severity = "high"
        category = "network"

    strings:
        $gate = /POST \/[\w\/]{0,40}gate\.php/ ascii nocase
        $panel = /POST \/[\w\/]{0,40}panel\/[\w\/]{0,40}\.php/ ascii nocase
        $agent = "Mozilla/4.0 (compatible; MSIE" ascii

    condition:
        $gate or ($panel and $agent)
}

rule network_suspicious_urls
{
    meta:
        author = "ThreatForge"
        description = "Contains an address on the Tor network or a raw Pastebin link"
        severity = "low"
        category = "network"

    strings:
        $tor = /[a-z2-7]{56}\.onion/ ascii wide
        $paste = /pastebin\.com\/raw\/\w{8}/ ascii wide nocase

    condition:
        any of them
}

rule network_ftp_upload
{
    meta:
        author = "ThreatForge"
        description = "The capture shows a file sent over FTP, which does not encrypt anything"
        severity = "low"
        category = "network"

    strings:
        $user = "USER " ascii
        $password = "PASS " ascii
        $upload = "STOR " ascii

    condition:
        (uint32(0) == 0xA1B2C3D4 or uint32(0) == 0xD4C3B2A1) and all of them
}
