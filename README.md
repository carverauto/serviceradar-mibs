# ServiceRadar MIBs

SNMP MIB modules used by [ServiceRadar](https://github.com/carverauto/serviceradar)
to show names instead of numeric OIDs.

- `mibs/standard/`: IETF, IANA, IEEE and Net-SNMP modules
- `mibs/vendor/<vendor>/`: vendor modules
- `mibs/community/<source>/`: modules, or newer versions, found only in a community collection
- `MANIFEST.csv`: the source, original path and SHA-256 of every file
- `packs.json`: the packs in order of precedence, their directories and their enterprise numbers
- `enterprises.json`: IANA enterprise numbers and the names of their organizations
- `severities.json`: the severity of notifications that are a problem or a recovery
- `tools/`, `tests/`: the scripts that check, compile and publish these files, and their tests
- `COMPILER_COMMIT`, `release-keys.json`: the compiler and public keys of [releases](RELEASING.md)

Files are unmodified copies, renamed to `<MODULE-NAME>.mib`. The same module name
can appear under several vendors with different contents, so resolve imports in
the vendor's own directory first, then in `standard`.

## Packs

A pack is one vendor directory, or one product line of a vendor that has two versions of a
module. A file is in the pack with the deepest directory around it. The packs in `packs.json`
start with `standard` and end with the community collections.

When several modules name the same OID, the standard module decides the name, then the pack that
has the enterprise number of the OID in `enterprises`, then the first pack in the list. A pack
has a number only if the number belongs to the vendor, going by the registry and the modules.
If two packs have the same number, the first one decides.

## Severities

A notification that is not in `severities.json` is informational. An entry needs a notification
that always means a problem or always means a recovery. One that reports every change of a state
is not listed. The notification needs the name that it has in the compiled catalog.

| Severity | Use |
| --- | --- |
| `critical` | The device or its load is about to stop, or data is at risk |
| `high` | A part or its redundancy has failed, or a routing session is lost |
| `medium` | A link, neighbor or session is down, or a limit or warning level is passed |
| `low` | A restart, a failed login or a change of the topology |
| `informational` | The recovery from one of the above |

## Changing files

The scripts need Python 3.11 or newer and nothing else. Run them from the top directory:

```sh
python3 -m tools.check
python3 -m unittest
```

After adding or changing a file under `mibs/`, change its row in `MANIFEST.csv`. The check names
every file that does not match. A new vendor also needs a pack in `packs.json`.

To update `enterprises.json`:

```sh
curl -sSf https://www.iana.org/assignments/enterprise-numbers.txt | python3 -m tools.update_enterprises
```

The registry also lists a contact person with an e-mail address for each number. The script stores
only the organization. It leaves out a record whose organization names the contact or has an e-mail
address or phone number in it. In old records the contact can be a part of the organization in other
ways. Those numbers are in a list in the script. Read the new names before you commit them, and add
a number to that list when its name has a person in it who is the contact.

To compile the MIBs, write the input of the
[compiler](https://github.com/carverauto/serviceradar/tree/staging/rust/snmp-mib-compiler) with
`python3 -m tools.compiler_manifest compiler-manifest.json`. [RELEASING.md](RELEASING.md) describes
releases and their signature.

## Sources

| Source | Repository | Path | Revision | Files |
| --- | --- | --- | --- | --- |
| net-snmp | <https://github.com/net-snmp/net-snmp> | `mibs/` | 8b28ce6bb7b9a4f3ad2e821e4fc7dce420f14ab1 | 75 |
| librenms | <https://github.com/librenms/librenms> | `mibs/` | 963ba1b36f0f4e62eed710cb19237a723671ff66 | 4778 |
| cisco/cisco-mibs v2 | <https://github.com/cisco/cisco-mibs> | `v2/` | as imported into carverauto/serviceradar at 87c0b56401 | 1628 |
| kmalinich | <https://github.com/kmalinich/snmp-mibs> | `/` | 4ad06ab6c6d205b2844495dae032ae23f1970c95 | 294 |
| hsnodgrass | <https://github.com/hsnodgrass/snmp_mib_archive> | `/` | a96880991cc57fdad06c56a1073b85585ef2f6a9 | 482 |

## Copyright

Each MIB belongs to its author, and the notice in the file applies. ServiceRadar
claims no rights in these files and grants no licence to them. Files whose notice
restricts copying are marked `restricted` in `MANIFEST.csv`.

If you own a file and want it removed, open an issue and we will remove it.
