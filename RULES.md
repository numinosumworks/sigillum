# Rules

Sigillum follows the [Numinosum Works rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). They apply only to Numinosum Works projects written in Blood.

Only the owner can approve an exception or change a rule. No exceptions are possible for S1, S4 and S7.

## Exceptions

Each one needs the rule number, the reason and when it will be looked at again.

| Rule | Exception | Reason | Looked at again |
|---|---|---|---|
| L1 | Sigillum calls the program `curl` for connections to the internet | Blood's encryption is not audited and must stay off the internet (BL4). See [decision 0001](docs/adr/0001-use-curl-for-the-internet.md) | Before the first release, and when Blood's encryption is audited |
