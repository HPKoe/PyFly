#!/bin/bash


DIRECTORIO="${1:-.}"  
EXT_ORIGINAL=".txt"
EXT_NUEVA=".csv"
CONTADOR=0

echo "🔍 Init conversion on : $DIRECTORIO"

# Procesar archivos
for archivo in "$DIRECTORIO"/*"$EXT_ORIGINAL"; do
    if [ -f "$archivo" ]; then  
        nuevo_nombre="${archivo%$EXT_ORIGINAL}$EXT_NUEVA"
        pyDsetToCSV.py  "$archivo" "$nuevo_nombre"
        rm "$archivo"
        ((CONTADOR++))
    fi
done

# Resultados
echo -e "\n✅ Conversion Donne:"
echo "• Process: $CONTADOR"

