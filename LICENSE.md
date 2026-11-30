# Licences

This repository uses two licences:

- the **data and the documentation** are under the
  [Open Government Licence v3.0](licences/open-government-licence-3.0.md);
- the **code** is under the [MIT Licence](licences/mit.md).

This page says which licence covers which files. The full text of each licence is in its own
file, linked above.

## Data and documentation: Open Government Licence v3.0

### What it covers

- `data/`: the dataset and its catalog;
- `ontology/`: the ontology and the SHACL shapes;
- `docs/` and every other Markdown file, except the licence files themselves: this page and the
  full texts in `licences/`;
- the release files attached to each GitHub release.

### Who holds the copyright

The curriculum content, the ontology and the SHACL shapes are Crown copyright, from the
Department for Education. The catalog and the documentation are copyright Oak National Academy.

### What you can do

- copy, publish, distribute and transmit the data and the documentation;
- adapt them;
- use them commercially and non-commercially, for example by combining them with other
  information or including them in your own product or application.

### What you must do

When you use the data, include this attribution:

> Contains public sector information licensed under the Open Government Licence v3.0.

Where possible, link to the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

### Do not misrepresent the data

The licence gives no right to suggest that the Department for Education or Oak National Academy
endorses you or your use of the data. If you adapt the data, make it clear that you have changed it.
This matters most for statutory content: do not present your changes as the official national
curriculum.

### What it does not cover

- personal data;
- departmental or public sector logos, crests and the Royal Arms;
- third-party rights that the Department for Education is not authorised to license, for example
  quoted material in the national curriculum that belongs to someone else;
- the Oak National Academy name, logo and branding.

The [full text of the Open Government Licence v3.0](licences/open-government-licence-3.0.md)
gives the licence's terms, its exemptions, its warranties and its governing law. The README's
[Using the data](README.md#using-the-data-licences-and-conditions) section gives the conditions
in full, including training AI models on the data.

## Code: MIT Licence

### What it covers

- `scripts/`: the scripts that build the release files in each format and check them, and load
  the data into a SQLite or PostgreSQL database;
- `tests/`: the tests of the scripts;
- `.github/`: the workflows;
- `pyproject.toml`, `uv.lock` and the other configuration files.

### Who holds the copyright

The code is copyright Oak National Academy, as the [full text of the MIT Licence](licences/mit.md)
states.

### What you can do

- use, copy, modify, merge, publish and distribute the code;
- sublicense it and sell copies of it;
- use it in commercial and non-commercial projects.

### What you must do

Include the copyright notice and the permission notice of the
[full text of the MIT Licence](licences/mit.md) in every copy, or substantial part, of the code.

### What it does not cover

The packages and libraries the code uses keep their own licences.

## Not sure which licence applies?

If a file is not listed above, or you are not sure which licence covers it,
[open an issue](https://github.com/oaknational/national-curriculum-dataset/issues/new/choose)
and we will let you know.
