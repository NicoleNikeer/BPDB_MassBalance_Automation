# Downstream code provenance

The calculation modules under `pipeline/downstream_original/` were copied directly from the original user-supplied BPDB archive and not rewritten.

Verified byte-for-byte identical copies (SHA-256):

- `sorting/extract_sorting_agseed_and_tslseed_v2.py` — `85c42f516921d726f5d16169d5f2eb4c1ab0919a50a76fc7f6d261ad09bb4889`
- `sorting/extract_sorting_ptab_v2.py` — `023b024844f1e073a353272433f5b73f5747a511e3f36c562b2eea3856d7df82`
- `sorting/extract_tables_with_paddleocr.py` — `0d779212d52d5552b7225edb847b019866dd576f93ef5a24fa8cba941899e53e`
- `sorting/extract_tsl_variety_guide_v2.py` — `ee6a688b700fef5a9307dd26b91cda48f163d955c34ec3c5cb256c17ad64dd45`
- `sorting/run_sorting_v2.py` — `2bfeacefeca6b83648ff0e211f07b8343b201b2893dea0e9f7d72b1daaaffb73`
- `sorting/sorting_processor_v2.py` — `f6bd8f4e76160af44f91097a8449fef68436c890c6aec90782d360cca4a99d49`
- `sorting/verified_agseed.py` — `b4132b45e00726531c5699f613736b1296303a13c642ed8efb61d98c50a0092d`
- `paste/paste_processing_processor.py` — `c1aa689f129498e4a02d0b611e9e678c43e8da9d867acb7a0625c5ad6aff5b02`
- `paste/run_paste_processing.py` — `0a691461714a61a1914ed62326ff9a0ec3f10a12aff1a2f3c67e26e20b65f42a`
- `peeled/peeled_processing_processor.py` — `1efe4082f1095b51f30b307d12d90df9d70c2859024966f1ffcdb1d20c8b906e`
- `peeled/run_peeled_processing.py` — `5d4348e008acc27c9dbb1ccabf81571018f440de0a268ecdb6129a3b233a1496`

The new `run_downstream.py` is orchestration code. It loads the original sorting allocation functions and imports the original paste/peeled processing functions. Its purpose is to make paths explicit, connect year-specific inputs, add mass-balance checks, and record provenance.
