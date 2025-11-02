#!/usr/bin/env python3
# Generals Imports
import sys
import numpy as np
import pandas as pd
from pathlib import Path

from scipy.interpolate import CubicSpline
from scipy.optimize import curve_fit

#ilabel = 'ITEM'

xlabel = "CG_JAVX"
# Y <--> Z are exchanges
zlabel = "CG_JAVY"
ylabel = "CG_JAVZ"

fxlabel = "JAV_FX"
# Y <--> Z are exchanges
fzlabel = "JAV_FY"
fylabel = "JAV_FZ"

dt = 1.0/300.0  # 300 Hz capture

gweight = 0.82  # Javeline weight

GG = 9.81267  # Braunschweig gravity


def obtener_nombre_base(ruta: str) -> str:
    return Path(ruta).stem


inputfile = sys.argv[1]
outputfile = sys.argv[2]

def omitvalue(x):
    return np.isnan(x) or x==0


def processFromArg():
    if len(sys.argv) < 3:
        print("Usage: python processCVSJ.py inputdataname outputCSV.csv")
        sys.exit(1)

    df = pd.read_csv(inputfile,
                     sep=",",
                     engine='python',
                     na_values=['', ' '],
                     on_bad_lines='warn')
                   

    ii = np.arange(len(df))
    #ii = df[ilabel].values
    iiw = []
    xcm = df[xlabel].values
    xcmw = []
    ycm = df[ylabel].values
    ycmw = []
    zcm = df[zlabel].values
    zcmw = []

    xf = df[fxlabel].values
    xfw = []
    yf = df[fylabel].values
    yfw = []
    zf = df[fzlabel].values
    zfw = []

    for it, ix, iy, iz, ixf, iyf, izf in zip(ii,
                                             xcm, ycm, zcm,
                                             xf, yf, zf):
        im = np.isnan(it) | \
            omitvalue(ix) | omitvalue(iy) | omitvalue(iz) |\
            omitvalue(ixf) | omitvalue(iyf) | omitvalue(izf)
            
        if not im:
            iiw.append(it)
            xcmw.append(ix)
            ycmw.append(iy)
            zcmw.append(iz)
            xfw.append(ixf)
            yfw.append(iyf)
            zfw.append(izf)
    ii = np.array(iiw)*dt
    sort_idx = np.argsort(ii)
    ii = ii[sort_idx]
    iiw = None
    xcm = np.array(xcmw)[sort_idx]
    xcmw = None
    ycm = np.array(ycmw)[sort_idx]
    ycmw = None
    zcm = np.array(zcmw)[sort_idx]
    zcmw = None
    xf = np.array(xfw)[sort_idx]
    xfw = None
    yf = np.array(yfw)[sort_idx]
    yfw = None
    zf = np.array(zfw)[sort_idx]
    zfw = None
    #df = None
    # Now we have clear data
    # Velocities
    vx = np.gradient(xcm, dt)
    vy = np.gradient(ycm, dt)
    vz = np.gradient(zcm, dt)
    speed = np.sqrt(vx**2 + vy**2 + vz**2)
    # Acceleration
    ax = np.gradient(vx, dt)
    ay = np.gradient(vy, dt)
    az = np.gradient(vz, dt)
    acel = np.sqrt(ax**2+ay**2+az**2)
    # Atract Angle
    sinAngle = (yf-ycm)/np.sqrt(
        (xf-xcm)**2 + (yf-ycm)**2 + (zf-zcm)**2)
    atracAngle = np.arcsin(sinAngle)*180/np.pi

    # Compute params
    

    ayp = CubicSpline(ii, ay, bc_type='natural')
    roots = ayp.solve(0.0)
    valid_roots = roots[(roots >= ayp.x[0]) & (roots <= ayp.x[-1])]
    
    indice_max = np.argmax(ay)
    a_max = ay[indice_max]
    Tp = ii[indice_max]

    # Start Point
    T1 = np.min(valid_roots)
    # Release Point
    T2 = np.max(valid_roots[valid_roots > Tp])

    def modelo_aceleracion(t, a0, Ts, n):
        """
        Parametric acceleration model with three time regimes

        Parameters:
        t : array_like - Vector of evaluation times
        a0 : float - Initial acceleration [m/s²]
        alpha : float - Exponential growth rate [1/s]
        Ts : float - Start time of exponential regime [s]
        n : float - Decay exponent

        Returns:
        a : ndarray - Vector of accelerations corresponding to each time t
        """
        t = np.asarray(t)
        assert Ts > T1 and Tp > Ts and T2 > Tp, "The times must comply with T1 < Ts < Tp < T2"
        assert a_max > 0, "Maximum acceleration must be positive"

        # Initialize result array with NaN for out-of-range values
        a = np.full_like(t, np.nan, dtype=np.float64)

        # Boolean masks for each regime
        mask1 = (t >= T1) & (t < Ts)
        mask2 = (t >= Ts) & (t < Tp)
        mask3 = (t >= Tp) & (t <= T2)

        # Regime 1: Linear
        a[mask1] = a0 * (t[mask1] - T1)/(Ts - T1)
        alpha=np.log(a_max/np.abs(a0))/(Tp-Ts)
        # Regime 2: Exponential growth
        a[mask2] = a0 * np.exp(alpha * (t[mask2] - Ts))

        # Regime 3: Polynomial decay
        delta_t = T2 - Tp
        a[mask3] = a_max * (1 - ((t[mask3] - Tp)/delta_t)**n)

        # Physical validation of results
        np.clip(a, None, a_max, out=a)  # Limit to maximum acceleration

        return a
    try:    
        params_guess = [a_max*0.15, (T1+Tp)*0.5, 4]
        tdl = np.linspace(T1, T2, 500)
        params_opt, cov = curve_fit(modelo_aceleracion, tdl, ayp(tdl),
                                    p0=params_guess, bounds=(
            [0,  T1 + dt*0.5, 0.1],
            [a_max,  T2 - dt*0.5, 10]
        ))
        a0, Ts, n = params_opt
        alpha=np.log(a_max/np.abs(a0))/(Tp-Ts)
    except Exception as e:
        print(f" Fit error {e}")
        raise Exception("Bad Data")

    # Acceleration PATH
    xp = CubicSpline(ii, xcm, bc_type='natural')
    D_X = np.abs(xp(T2) - xp(T1))

    # Launch elevation
    yp = CubicSpline(ii, ycm, bc_type='natural')
    D_Y = np.abs(yp(T2) - yp(T1))

    # Acceleration time
    D_T = T2 - T1

    vxp = CubicSpline(ii, vx, bc_type='natural')
    vyp = CubicSpline(ii, vy, bc_type='natural')
    vzp = CubicSpline(ii, vz, bc_type='natural')
    velp = CubicSpline(ii, speed, bc_type='natural')

    axp = CubicSpline(ii, ax, bc_type='natural')
    # ayp = CubicSpline(ii, ay, bc_type='natural') already
    azp = CubicSpline(ii, az, bc_type='natural')
    # acelp = CubicSpline(ii, speed, bc_type='natural')

    # Release Velocities
    V_X = np.abs(vxp(T2))
    V_Y = vyp(T2)
    V_Z = vzp(T2)
    # Release angle
    RV_A = np.arcsin(V_Y/np.sqrt(V_X**2+V_Y**2+V_Z**2))*180.0/np.pi
    # Release atract angle
    atracAnglep = CubicSpline(ii, atracAngle, bc_type='natural')
    RA_A = atracAnglep(T2)
    # Kinetic transference
    DU_K = (velp(T2)**2 - velp(T1)**2)*gweight*0.5
    # Potential transference
    DU_H = GG*gweight*D_Y
    # Launch Work
    U_L = DU_K + DU_H
    # Mean Power
    P_ME = U_L/D_T
    # Maximum Power
    P_MA = (axp(tdl)*vxp(tdl) +
            ayp(tdl)*vyp(tdl) +
            azp(tdl)*vzp(tdl)).max()*gweight

    # Write Output
    vacio = False
    try:
        vacio = not bool(open(outputfile, 'r').read(1))
    except FileNotFoundError:
        vacio = True
    with open(outputfile, 'a') as ffl:
        if vacio:
            # Write columns names
            ffl.write("LABEL,T1,TS,TP,T2,A0,ALPHA,N,AMAX," +
                      "DX,DY,DT,VX,VY,VZ,RVA,RAA,DUK,DUH," +
                      "UL,PME,PMA\n")
        # Write computes
        ffl.write(f"{obtener_nombre_base(inputfile)},{T1},{Ts},{Tp},{T2},{a0},{alpha},{n},{a_max}," +
                  f"{D_X},{D_Y},{D_T},{V_X},{V_Y},{V_Z},{RV_A},{RA_A},{DU_K},{DU_H}," +
                  f"{U_L},{P_ME},{P_MA}\n")


if __name__ == "__main__":
    try:
        processFromArg()
    except Exception as e:
        print(f"Error on file: {inputfile}")
        print("Error ", e)
