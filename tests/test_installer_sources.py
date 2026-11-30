from dotpart.setup.installer import PrerequisiteInstaller


def test_winget_bootstrap_only_accepts_https_on_trusted_hosts() -> None:
    verifier = PrerequisiteInstaller._trusted_bootstrap_host
    assert verifier("https://aka.ms/getwinget") is True
    assert verifier("https://download.microsoft.com/package.msixbundle") is True
    assert verifier("https://release-assets.githubusercontent.com/package") is True
    assert verifier("http://aka.ms/getwinget") is False
    assert verifier("https://aka.ms.evil.example/getwinget") is False
    assert verifier("https://example.com/winget.msixbundle") is False
