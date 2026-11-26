# Modified 2026-11-25 for local Milestone 1E (GPL-3.0).
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from dataclasses import replace

from modules.burn.checks import check_burn, has_errors
from modules.burn.diagnostics import hardware_report, sha256_file
from modules.burn.fake import blank_bd_r, used_bd_re
from modules.burn.iso_info import IsoInfo, BD50_BYTES
from modules.burn.macos import (MacBackend, assign_burn_targets, parse_can_write_bd,
                               parse_drive_list, parse_media_status, parse_write_capabilities)
from modules.burn.model import BurnError, BurnOptions, Drive, Media, SECTOR, resolve_speed, speed_factor


class CapabilityTests(unittest.TestCase):
    def test_firmware(self):
        d = parse_drive_list('<deviceList><device index="1" name="UJ260"><firmware revision="1.00"/><interconnect name="USB"/></device></deviceList>')[0]
        self.assertEqual((d.name, d.firmware, d.interconnect), ('UJ260', '1.00', 'USB'))

    def test_capabilities_preserve_reported_tokens(self):
        text = 'CD-Write: -R, -RW, CDText\nDVD-Write: -R DL\nBD-Write: -R, -RE, -R XL, -RE DL'
        caps = parse_write_capabilities(text)
        self.assertEqual(caps['BD'], ['-R', '-RE', '-R XL', '-RE DL'])
        self.assertIn('CDText', caps['CD'])
        self.assertTrue(parse_can_write_bd(text))

    def test_unknown_not_inferred(self):
        self.assertEqual(parse_write_capabilities('unknown'), {})
        self.assertIsNone(parse_can_write_bd('unknown'))
        self.assertFalse(parse_can_write_bd('CD-Write: -R'))
        self.assertNotIn('-RE DL', parse_write_capabilities('BD-Write: -R, -RE')['BD'])

    def test_unique_device(self):
        d = Drive('1', 'UJ260')
        assign_burn_targets([d], [('UJ260 via USB (unsupported)', 'IOService:/a')])
        self.assertEqual(d.device, 'IOService:/a')
        self.assertFalse(d.target_unresolved)

    def test_duplicate_models_blocked(self):
        drives = [Drive('1', 'UJ260'), Drive('2', 'UJ260')]
        assign_burn_targets(drives, [('UJ260 via USB', 'IOService:/a'), ('UJ260 via USB', 'IOService:/b')])
        self.assertTrue(all(d.target_unresolved for d in drives))

    def test_prefix_and_duplicate_path_not_used(self):
        a, b = Drive('1', 'UJ26'), Drive('2', 'UJ260')
        assign_burn_targets([a,b], [('UJ260 via USB', 'IOService:/a')])
        self.assertTrue(a.target_unresolved)
        self.assertFalse(b.target_unresolved)
        assign_burn_targets([a,b], [('UJ26 via USB', 'IOService:/a'), ('UJ260 via USB', 'IOService:/a')])
        self.assertTrue(a.target_unresolved and b.target_unresolved)

    def test_unresolved_blocks_preflight(self):
        self.assertTrue(has_errors(check_burn(IsoInfo('x', SECTOR, has_bdmv=True), Drive('1','x',target_unresolved=True), blank_bd_r())))

    def test_large_media_no_fixed_50gb_limit(self):
        m = Media(present=True,media_class='BD',kind='BD-R',blank=True,free_blocks=48_000_000)
        d = Drive('1','x',True)
        self.assertFalse(has_errors(check_burn(IsoInfo('x', BD50_BYTES+SECTOR, has_bdmv=True),d,m)))
        self.assertTrue(has_errors(check_burn(IsoInfo('x',m.capacity_bytes+SECTOR,has_bdmv=True),d,m)))

    def test_report_capacity_exact(self):
        m = used_bd_re(50)
        self.assertEqual(hardware_report(Drive('1','x'),m)['media']['usable_bytes'],BD50_BYTES)
        self.assertIsNone(hardware_report(None,replace(m,busy=True))['media']['usable_bytes'])

    def test_negative_sector_count_rejected(self):
        m = parse_media_status('<statusdoc><deviceStatus><mediaInfo><mediaClass value="BD"/><freeSpace blockCount="-1"/></mediaInfo></deviceStatus></statusdoc>')
        self.assertEqual(m.free_blocks,0)

    def test_stale_speed_falls_back(self):
        self.assertEqual(resolve_speed('6x', used_bd_re()),'2x')
        self.assertEqual(resolve_speed('2', used_bd_re()),'2x')
        self.assertEqual(resolve_speed('6x',Media(present=True)), '')

    def test_invalid_speeds(self):
        for value in ('nan','inf','-1','0','abc'):
            self.assertIsNone(speed_factor(value))


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.iso = Path(self.tmp.name)/'test.iso'; self.iso.write_bytes(bytes(SECTOR))
        self.drive = Drive('1','UJ260',True,device='IOService:/a',firmware='1')
        self.media = used_bd_re(50)
        self.backend = MacBackend()
        self.backend.list_drives = Mock(return_value=[self.drive])
        self.backend.media_info = Mock(return_value=self.media)
        self.options = BurnOptions(speed='2x',verify=True,erase=True,expected_media=self.media)

    def test_valid_target(self):
        self.backend.validate_target(self.drive,str(self.iso),self.options)

    def test_burn_uses_explicit_device_and_verify_flags(self):
        report = Mock(); report.cancelled.return_value = False
        proc = Mock(); proc.stdout = iter(['MESSAGE:Writing\n','PERCENT:100\n','MESSAGE:Verify\n','PERCENT:100\n']); proc.wait.return_value = 0
        with patch('modules.burn.macos.subprocess.Popen', return_value=proc) as popen:
            result = self.backend.burn(self.drive,str(self.iso),self.options,report)
        cmd = popen.call_args.args[0]
        self.assertEqual(cmd[cmd.index('-device')+1], self.drive.device)
        self.assertIn('-verifyburn', cmd)
        self.assertIn('-erase', cmd)
        self.assertTrue(result.verified)

    def test_target_changed_blocks_before_popen(self):
        self.backend.list_drives.return_value = [replace(self.drive, device='IOService:/b')]
        report = Mock(); report.cancelled.return_value = False
        with patch('modules.burn.macos.subprocess.Popen') as popen:
            with self.assertRaises(BurnError): self.backend.burn(self.drive,str(self.iso),self.options,report)
            popen.assert_not_called()

    def test_media_changed_blocks(self):
        self.backend.media_info.return_value = used_bd_re(25)
        with self.assertRaises(BurnError): self.backend.validate_target(self.drive,str(self.iso),self.options)

    def test_unconfirmed_erase_blocks(self):
        with self.assertRaises(BurnError): self.backend.validate_target(self.drive,str(self.iso),replace(self.options,erase=False))

    def test_speed_changed_blocks(self):
        self.backend.media_info.return_value = replace(self.media,speeds=['4x'])
        with self.assertRaises(BurnError): self.backend.validate_target(self.drive,str(self.iso),self.options)

    def test_hash_matches_and_detects_change(self):
        before = sha256_file(self.iso)
        self.assertEqual(before,hashlib.sha256(bytes(SECTOR)).hexdigest())
        self.iso.write_bytes(b'changed')
        self.assertNotEqual(sha256_file(self.iso),before)

    def test_hash_rejects_directory(self):
        with self.assertRaises(ValueError): sha256_file(self.tmp.name)

if __name__ == '__main__': unittest.main()
