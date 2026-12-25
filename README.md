# ServiceRadar MIBs

SNMP MIB modules used by [ServiceRadar](https://github.com/carverauto/serviceradar)
to show names instead of numeric OIDs.

- `mibs/standard/`: IETF, IANA, IEEE and Net-SNMP modules
- `mibs/vendor/<vendor>/`: vendor modules
- `mibs/community/<source>/`: modules, or newer versions, found only in a community collection
- `MANIFEST.csv`: the source, original path and SHA-256 of every file

Files are unmodified copies, renamed to `<MODULE-NAME>.mib`. The same module name
can appear under several vendors with different contents, so resolve imports in
the vendor's own directory first, then in `standard`.

## Sources

| Source | Repository | Path | Revision | Files |
| --- | --- | --- | --- | --- |
| net-snmp | <https://github.com/net-snmp/net-snmp> | `mibs/` | 8b28ce6bb7b9a4f3ad2e821e4fc7dce420f14ab1 | 76 |
| librenms | <https://github.com/librenms/librenms> | `mibs/` | 963ba1b36f0f4e62eed710cb19237a723671ff66 | 4778 |
| cisco/cisco-mibs v2 | <https://github.com/cisco/cisco-mibs> | `v2/` | as imported into carverauto/serviceradar at 87c0b56401 | 1628 |
| kmalinich | <https://github.com/kmalinich/snmp-mibs> | `/` | 4ad06ab6c6d205b2844495dae032ae23f1970c95 | 294 |
| hsnodgrass | <https://github.com/hsnodgrass/snmp_mib_archive> | `/` | a96880991cc57fdad06c56a1073b85585ef2f6a9 | 482 |

## Copyright

Each MIB belongs to its author, and the notice in the file applies. ServiceRadar
claims no rights in these files and grants no licence to them. Files whose notice
restricts copying are marked `restricted` in `MANIFEST.csv`.

If you own a file and want it removed, open an issue and we will remove it.
