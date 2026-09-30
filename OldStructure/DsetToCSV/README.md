# pyDatasetToCSV - Biomechanical Data Formatter

## Purpose 🎯
A Python 3 utility for converting biomechanical sensor data files into structured CSV format with automatic encoding detection. Designed for sports science and movement analysis applications.

## Key Features ✨
- **Automatic Encoding Detection**: Uses `chardet` library to handle multiple text encodings (UTF-8, Latin-1, Windows-1252)
- **Standardized Headers**: Implements 150+ biomechanical parameters including:
  - Joint angles and velocities (Elbow, Shoulder, Wrist)
  - Force and moment measurements
  - Energy calculations (Kinetic, Potential, Rotational)
  - Body segment metrics (Hip, Thorax, Pelvis)
- **Data Sanitization**: Skips first 5 lines of raw input files to remove metadata

## Installation 📦
```bash
pip install chardet
```

## Usage 🚀
```bash
python pyDatasetToCSV.py [INPUT_FILE] [OUTPUT_CSV]
```
**Example:**
```bash
python pyDatasetToCSV.py sensor_data.txt analysis_output.csv
```

## Input/Output Specification 📄
| | Format | Content | Example |
|---|---|---|---|
**Input** | `.txt` | Raw sensor data with 5-line header | [Sample Input](#) |
**Output** | `.csv` | Tab-separated values with standardized columns | [Sample Output](#) |

## Technical Requirements ⚙️
- Python 3.6+
- Dependencies: `chardet`

## Data Structure 📊
```mermaid
graph TD
  A[Raw Sensor Data] --> B{Encoding Detection}
  B -->|UTF-8| C[Read Data]
  B -->|Latin-1| C
  B -->|Windows-1252| C
  C --> D[Header Removal<br>(First 5 Lines)]
  D --> E[Standard Header Injection]
  E --> F[CSV Generation]
```

## Error Handling ⚠️
- Missing arguments: Shows usage instructions
- File not found: Standard Python IO errors
- Encoding fallback: Uses replacement characters for undecodable bytes

## Development Roadmap 🗺️
1. [ ] Add unit tests for different encodings
2. [ ] Implement batch processing mode
3. [ ] Add JSON configuration for headers
4. [ ] Support real-time data streaming

# TXT-to-CSV Batch Converter 🔄

## Purpose 🛠️
Bash automation script for mass-converting biomechanical data files from `.txt` to standardized `.csv` format using `pyDsetToCSV.py`. Designed for laboratory environments processing multiple sensor data files.

## Key Features ⚡
```mermaid
graph LR
  A[Input Directory] --> B[[.txt Files]]
  B --> C[Conversion Engine]
  C --> D[[.csv Files]]
  D --> E[Cleanup]
  style C fill:#4CAF50,stroke:#388E3C
```

# processInD.sh - Batch processor

### Core Functionality
- **Batch Processing**: Automatically converts all `.txt` files in specified directory to formated `.csv`
- **Safe Deletion**: Removes original files **after successful conversion**
- **Progress Tracking**: Real-time counter with emoji status indicators
- **Flexible Path Handling**: Defaults to current directory if none specified

## Requirements 📋
```bash
# Dependencies
- Python 3.6+ with chardet
- pyDsetToCSV.py in $PATH
- Bash 4.2+ (macOS/Linux/WSL)
```

## Usage 🚀
```bash
./processInD.sh [-d|--directory] [target_dir]
```

### Examples:
```bash
# Convert current directory
./processInD.sh

# Specific directory
./processInD.sh -d ~/lab/data/raw_measurements

# Verbose output
./processInD.sh --directory /mnt/sensor_data | tee conversion.log
```

## Safety Notes ⚠️
```diff
+ Original .txt files are PERMANENTLY DELETED after conversion
- Ensure backups exist before first use
! Does NOT process subdirectories
```

## Workflow Breakdown
1. **Initialization**: Checks directory validity
2. **File Discovery**: Finds all `.txt` files
3. **Conversion Pipeline**:
   ```bash
   for each .txt file:
       python pyDsetToCSV.py input.txt output.csv
       rm input.txt
   ```
4. **Reporting**: Displays conversion statistics

## Conversion Log Example 📝
```terminal
🔍 Init conversion on : /data/2025-10-21
Processing: subject01_kinematics.txt → subject01_kinematics.csv
Processing: subject02_forceplate.txt → subject02_forceplate.csv

✅ Conversion Done:
• Processed: 2 files
• Storage Saved: 48MB
```


## License 📄
MIT License - Part of Biomechanics Toolkit 2025, Free for academic and commercial use


