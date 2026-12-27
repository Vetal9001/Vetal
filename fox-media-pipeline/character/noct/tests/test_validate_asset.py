import unittest
from validate_asset import validate, REQUIRED_BONES, REQUIRED_VISEMES, REQUIRED_CLIPS
class NoctAssetTests(unittest.TestCase):
    def test_incomplete_asset_is_blocked(self):
        errors=validate({"character_id":"NOCT"})
        self.assertTrue(any("missing required bones" in e for e in errors))
        self.assertTrue(any("missing visemes" in e for e in errors))
        self.assertTrue(any("missing performance clips" in e for e for e in errors))
    def test_complete_contract_passes(self):
        m={"character_id":"NOCT","canon_version":"T1-VELVET_T2-PLUSH","owner_approved":True,
           "source_mesh_sha256":"a"*64,"texture_manifest_sha256":"b"*64,"bones":sorted(REQUIRED_BONES),
           "visemes":sorted(REQUIRED_VISEMES),"performance_clips":sorted(REQUIRED_CLIPS),
           "hands_independent_digits":True,"jaw_and_lips_deform":True,"foot_contact_tested":True,
           "prop_contact_tested":True,"character_qc_pass":True}
        self.assertEqual(validate(m),[])
if __name__=="__main__": unittest.main()
