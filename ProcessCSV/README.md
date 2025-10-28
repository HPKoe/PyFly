
# 🏹 Javelin Launch Sensor Processor

This Python script processes high-frequency sensor data from javelin launch experiments to extract biomechanical and energetic parameters. It is designed for researchers and engineers working on sports biomechanics, especially those modeling javelin flight dynamics and validating launch mechanics.

## 📦 Features

- Parses raw sensor data from CSV files (300 Hz sampling)
- Filters and interpolates center-of-gravity and force data
- Computes velocity, acceleration, and trajectory angles
- Identifies key launch phases: start, peak, and release
- Fits a parametric acceleration model across three regimes
- Calculates kinetic and potential energy transfer
- Estimates mean and peak power output during launch

## 🚀 Usage

```bash
python processCVSJ.py input_data output_metrics.csv
```

- `input_data`: Name of the input `.csv` file (without extension), tab-separated format
- `output_metrics.csv`: Output file where computed parameters will be appended

## 📊 Output Parameters

The script appends a row to the output CSV with the following metrics:

| Parameter | Description |
|----------|-------------|
| T1, TS, TP, T2 | Key timestamps: start, model onset, peak, release |
| A0, ALPHA, N, AMAX | Fitted acceleration model parameters |
| DX, DY, DT | Displacement and duration of acceleration phase |
| VX, VY, VZ | Release velocity components |
| RVA | Release vertical angle |
| RAA | Release attraction angle |
| DUK, DUH | Kinetic and potential energy transfer |
| UL | Total launch work |
| PME, PMA | Mean and peak power output |

## 📁 Input Format

The input CSV must contain tab-separated columns with the following labels:

- `ITEM`: Frame index
- `CG_JAV`, `CG_JAV.1`, `CG_JAV.2`: X, Z, Y coordinates of javelin CG
- `JAV_F`, `JAV_F.1`, `JAV_F.2`: X, Z, Y components of javelin Front

## 🧪 Applications

- Experimental validation of javelin flight models
- Athlete performance analysis and training feedback
- Energetic profiling of launch mechanics
- Integration with FEM and motion capture pipelines

## ⚙️ Requirements

- Python 3
- NumPy
- Pandas
- SciPy

Install dependencies with:

```bash
pip install numpy pandas scipy
```

