
import sys
import os
import pandas as pd

#Get First Argument
def main():
    if len(sys.argv)<3:
        print("Usage: python pyDasetToCSV.py inputdata.txt outputCSV.csv")
        sys.exit(1)
    inputfile=sys.argv[1]
    outputfile=sys.argv[2]
    #Processing Here TODO
    
if __name__=="__main__":
    main()
    
