git clone https://github.com/HPKoe/Javelin-Simulation.git
cd Javelin-Simulation
source venv/bin/activate
./processInD.sh ./sample_data   # outputs to DsetToCSV
python simulate_throw.py --athlete profile_01.json   # runs simulation
# References: README.md, @Doc/Javelin_FlightModel_v3.tex, @Doc/SportMech.bib