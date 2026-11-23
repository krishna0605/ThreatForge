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

## Hidden data in pictures

**What it does.** Finds data that was hidden in the lowest bits of the colors, and says about how much. A second, exact check looks for anything attached after the end of a picture. It needs no model.

**What it looks at.** 27 values from three known methods: RS analysis, sample pairs and weighted stego. Each one estimates which share of the lowest bits was replaced, for the whole picture and for parts of it.

**What it learned from.** 10,000 grey photos from [BOSSbase](https://dde.binghamton.edu/download/), 5,000 color photos from [ALASKA2](https://www.kaggle.com/c/alaska2-image-steganalysis) and 3,000 made graphics such as charts and logos. Many were resized, cropped, brightened or saved as JPEG before, because people do that too. Each picture was measured unchanged and with data hidden in one of four ways. All versions of one photo stayed in the same part.

| Part | Measured pictures |
|---|---|
| Learning | 50,332 |
| Choosing the two limits | 11,044 |
| Judging | 10,624 |

**How good it is.** At the limit "suspicious", 0.85% of the unchanged pictures are flagged.

| Room used for hidden data | Found |
|---|---|
| Less than 5% | 58.1% |
| 5 to 10% | 87.2% |
| 10 to 20% | 97.6% |
| 20 to 50% | 99.2% |
| More than half | 99.9% |

**Where it goes wrong.**

- JPEG, WebP and GIF change or replace the lowest bits themselves. The colors of these files are not checked, and the result says so. Attachments are still found.
- Short messages stay unnoticed, and so do methods that hide data in other places than the lowest bits.
- Pictures with very strong noise can be flagged by mistake.

**Train it again.** Download both photo collections, then run this in `hf-ml-service`:

```bash
python -m training.pictures prepare <folder with bossbase/ and alaska2/> <work folder>
python -m training.pictures train <work folder>
python -m training.release <work folder> pictures <version>
```

## Network captures

**What it does.** Names port scans, searches for computers, floods and password guessing, and says who did it to whom.

**How it decides.** Attacks are recognized by counting: how many ports, addresses or sign-ins one computer tried, and how fast. The model then compares the connections with recorded attacks. If most of them are similar, the finding counts fully. If not, it counts less.

**What it looks at.** 14 values per connection that every capture contains, such as packets, bytes, duration and flags. It never looks at addresses or port numbers, because those would only fit the network where the data was recorded.

**What it learned from.** [CICIDS2017](https://www.unb.ca/cic/datasets/ids-2017.html): 1.9 million connections with content, recorded during five days. 1,147,858 of them were used for learning, 382,633 for judging. They were also replayed ten times slower and faster, so that the model does not learn the speed of one laboratory.

**How good it is.** At the limit "suspicious", it recognized practically all connections of the attacks in the test and flagged 1.9% of the ordinary ones. A single flagged connection is no finding. That takes at least 20 that belong together.

To see what it does with attacks it does not know, each kind was left out of the training once:

| Attack it never saw | Connections recognized |
|---|---|
| Floods (DDoS, Hulk, GoldenEye, Slowhttptest, slowloris) | 86 to 100% |
| Guessing FTP passwords | 42.4% |
| Guessing SSH passwords | 0.7% |

**Where it goes wrong.**

- Slow attacks that stay below the counting limits are missed, for example one try every few minutes.
- Password guessing on services that are missing in the data, such as Remote Desktop, is named but only rated as suspicious.
- Backup and monitoring programs that contact many computers can look like a search for computers.
- Encrypted contents are not read.

**Train it again.** Download CICIDS2017 as CSV files, then run this in `hf-ml-service`:

```bash
python -m training.connections prepare <folder with the .csv files> <work folder>
python -m training.connections train <work folder>
python -m training.release <work folder> connections <version>
```

## How a model is stored

A model is a file of plain number tables. Opening it can never run code, and it needs no machine learning library, only NumPy. Before a model is used, the service compares its size and checksum with the registry.
