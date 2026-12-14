# Progress Notes

## 12/26

- Imported data from 2011 - 2026 with only a few errors
- Identified multiple errors
  - Swap "SampleID" and "SampleNo" in `Vendor Data` sheet
  - Bad nist serial number ("212-E10" should be "212-E-10")
  - Missing uncertainties
  - etc
  - Missing serial numbers

- To differentiate file overlap, added `fy` (fiscal year), `analyte`, and
  `diluent` fields

## TODO

### Current

- [ ] Further fixes based on convo with gas group
- [ ] Serial number -> nist serial number mapping (where are we missing things?)
- [ ] ROA?
- [ ] Initial deploy (Talk with Marcus)
- [ ] list of duplicates (with brandon)
- [ ] Errors (with brandon)

### Other

- [ ] Add user authentication?
- [ ] Link to SRM values database
- [ ] Link to SRM inventory database
