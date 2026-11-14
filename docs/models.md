# Models

What each model in the scanner looks at, what it learned from, how good it is, and where it goes wrong. The numbers come from files the model never saw in training. They are also stored in `hf-ml-service/app/ml/models/model_registry.json`.

## Windows programs

**What it does.** Reads the structure of a program and says how similar it is to known malware. It never runs the program.

**What it looks at.** 1,237 values: size, sections and how random they are, Windows functions and libraries, text inside the file, how the bytes are spread, whether there is a signature, an icon and version details. One piece of code measures them for training and for scans, so both see the same.

**What it learned from.** [EMBER 2018](https://github.com/elastic/ember): measurements of 800,000 real programs, half of them malware. EMBER holds no programs, only what was measured in them.

| Part | Programs | First seen |
|---|---|---|
| Learning | 513,586 | Before October 2018 |
| Choosing the two limits | 86,414 | October 2018 |
| Judging | 200,000 | November and December 2018 |

The parts are divided by time, because a scanner also meets programs that are newer than what it learned from.

**How good it is.**

| Limit | Score | Malware found | Ordinary programs flagged |
|---|---|---|---|
| Suspicious | 50 | 93.3% | 0.97% |
| Malicious | 80 | 73.9% | 0.07% |

A random malware program is rated above a random ordinary one in 99.4% of all cases (area under the curve 0.9942).

On a Windows 11 computer, 2,314 installed programs were rated as well. None was flagged.

**Where it goes wrong.**

- It learned from programs of 2018. Newer malware can look different, so expect to find less of it than the table says.
- One in fifteen malware programs in the test was rated as ordinary.
- Packed or encrypted ordinary programs, such as some installers and games, can be flagged.
- It only reads Windows programs. Scripts, documents and Linux programs get other checks.
- It says that a signature is present, not that it is valid.

**Train it again.** Download EMBER 2018, then run this in `hf-ml-service`:

```bash
pip install -r training/requirements.txt
python -m training.programs prepare <folder with the .jsonl files> <work folder>
python -m training.programs train <work folder>
python -m training.programs judge <work folder>
python -m training.check_folder <work folder>/programs.npz <work folder>/programs.json <folder with ordinary programs>
python -m training.release <work folder> programs <version>
```

This takes about ten minutes on a computer with 12 cores and 8 GB of free memory.

## How a model is stored

The program model is a file of plain number tables. Opening it can never run code, and it needs no machine learning library, only NumPy. Before a model is used, the service compares its size and checksum with the registry.
