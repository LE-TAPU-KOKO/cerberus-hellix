rule HellixTrainingMarker {
  strings:
    $demo = "HELLIX_SAFE_TRAINING_ARTIFACT"
  condition:
    $demo
}
rule PrivateKeyHeader {
  strings:
    $a = "-----BEGIN PRIVATE KEY-----"
    $b = "-----BEGIN RSA PRIVATE KEY-----"
    $c = "-----BEGIN OPENSSH PRIVATE KEY-----"
    $d = "-----BEGIN EC PRIVATE KEY-----"
  condition:
    any of them
}
rule MacroProjectIndicator {
  strings:
    $project = "vbaProject.bin" nocase
  condition:
    uint16(0) == 0x4b50 and $project
}
rule PortableExecutable {
  condition:
    filesize >= 64 and uint16(0) == 0x5a4d and uint32(uint32(0x3c)) == 0x00004550
}
