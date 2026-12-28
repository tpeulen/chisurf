# Metadata Editor

Write down what a measurement or a deposit is about (sample, buffer, temperature, authors) in fields that are checked, and keep it as a JSON file.

The same editor is part of Burst Selection (the metadata of an export) and of [Zenodo Deposit](chisurf:tool/zenodo_deposit).

## Steps

1. Choose the [Schema](chisurf:tool/metadata_editor#schema): **free-form** has no given fields, **flrCIF** has those of a FRET experiment (pH, temperature, ionic strength, buffer, labelling fractions), **Zenodo** those of a deposit (title, creators, licence, dates). What you have typed stays when you change it.
2. [Open](chisurf:tool/metadata_editor#open) a `.json` file, or start with empty fields.
3. Fill in the fields. For anything without a field, type a key and a value and press [Add entry](chisurf:tool/metadata_editor#add_extra). Select a row and press Delete to remove it.
4. Correct what is listed in red.
5. [Apply](chisurf:tool/metadata_editor#apply) writes the open file, [Save as…](chisurf:tool/metadata_editor#save_as) a new one. **Cancel** goes back to what is on disk.

## Results

A JSON file with one object. Values are stored as you typed them.

## Problems

- **Apply** is grey: an entry is still wrong. A number must be a number (write 150, not "150 mM"; the unit belongs to the field), a date has the form YYYY-MM-DD, a required field must not be empty.
- Creators for Zenodo: one person per line, `Family, Given; Affiliation; ORCID`.

## Learn more

- Theory: [Metadata records — typed fields plus free-form extras](docs/concepts/metadata_editor.md)
- Guide: [Editing a metadata record](docs/guides/113_metadata_editor.md)
