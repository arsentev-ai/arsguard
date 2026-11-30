# Training and evaluation scripts

This folder holds the scripts that built the data, trained the model and evaluated it. They are published to document the method. They expect a single GPU and the folder layout used during training.

The order is as follows:

1. `build_data.py` and `build_mix.py` assemble the first version of the data from open datasets and web pages.
2. `gen.py` generates the native attack and benign pairs.
3. `clean_gen.py` checks the language, removes duplicates and splits the generated set.
4. `build_v2.py` adds more open datasets, translates part of the English data and separates the exam and final test sets.
5. `train.py` trains in rounds and keeps the round with the best exam score.
6. `eval_final.py` and `thr.py` compare models on all test sets and thresholds.
7. `gen_test.py` builds the independent test.
8. `judge.py` re-checks labels with a separate model.

Comments in the scripts are partly in Russian.
