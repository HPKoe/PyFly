#!/bin/bash


DIRECTORIO="${1:-.}"  
OUT="../DataProc.csv"

rm $OUT

echo "🔍 Init proccesing on : $DIRECTORIO"

for archivo in "$DIRECTORIO"/*"$EXT_ORIGINAL"; do
    if [ -f "$archivo" ]; then                       
        processCVSJ.py "$archivo"  "$OUT"               
    fi
done

echo -e "\n✅  Done:"