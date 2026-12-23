# Post-Processing Scripts

This folder contains scripts that were applied after the initial reference tables were created
by the `creating_from_scratch/` pipeline. Run them in the order listed below.

---

## Pipeline order

| Order | Script | Description |
|-------|--------|-------------|
| 1 | `find_orphaned_participants.py` | Reconstructs participant records that were missing from the table and re-links them to their audio records |
| 2 | `correct_db_column_types.py` | Fixes column types (initiative flags, durations) and cleans backslash-escaped values in name fields |
| 3 | `assign_gbl_uuids.py` | Assigns GBL UUIDs to audio records and propagates them to downstream tables |

---

## Script details

### `find_orphaned_participants.py`

An "orphaned participant ID" is a participant UUID that appears in an audio record's
participant list but has no corresponding row in the participants table. This script:
1. Identifies all orphaned UUIDs using the output of `clean_up_audio_table.py`'s
   `verify_participant_id_linkage` step
2. Looks each up in the metadata JSON to reconstruct the full participant record
3. Appends the recovered records to the participants table with new GBL UUIDs

**Requires** `audio_records_w_orphaned_part_ids.csv` produced by
`creating_from_scratch/clean_up_audio_table.py`.

---

### `correct_db_column_types.py`

Final type corrections for both tables:
- **Audio table:** initiative columns cast to 0/1 integer flags; duration columns cast to
  float; `directory_assignment` filled and cast to string
- **Participants table:** column ordering applied from `all_participants_db_columns.csv`;
  backslash-escaped quotes in name fields cleaned (`John\"Doe\"` --> `John 'Doe'`)

**Requires** `all_participants_db_columns.csv` (one column name per row in desired order).
Generate it from the current participants table with:
```python
pd.DataFrame(participants_df.columns).to_csv('all_participants_db_columns.csv', index=False, header=False)
```

---

### `assign_gbl_uuids.py`

Assigns a `uuid4` GBL UUID to every audio record (the participants table already had UUIDs;
the audio table did not), verifies no collisions with existing participant UUIDs, then
propagates the new UUID to any downstream analysis tables.

**NOTE:** the `DOWNSTREAM_TABLES` list in this script is project-specific (referencing the
GBL PNAS and Grenon analysis tables). Update or remove those entries to match the downstream
tables in your own project. If you have no downstream tables to update, you can run only
Phase 1 by setting `phase = "1"` in the `__main__` block.

---

## Notes

- Update `AUDIO_DB_INPUT`, `PARTICIPANTS_DB_INPUT`, and output paths in each script's
  `__main__` block before running.
- UUID assignment (`assign_gbl_uuids.py`) uses `uuid4()` and is not reproducible; save
  output tables immediately.
