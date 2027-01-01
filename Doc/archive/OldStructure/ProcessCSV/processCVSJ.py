#!/usr/bin/env python3
# Generals Imports
from signal import pause
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from scipy.interpolate import CubicSpline
from scipy.optimize import curve_fit


# Helper functions and class

def dragCm(alpha: float):
    try:
        return \
            float(-2.e-6 * np.float_power(alpha, 3) +
                  0.000242 * np.float_power(alpha, 2) +
                  0.0077)
    except Exception as e:
        print(f"error {e} : {alpha}")
        a = input()
        return 0


def sustCm(alpha: float):
    try:
        return \
            float(-2.e-6 * np.float_power(alpha+5, 3) +
                  0.000235 * np.float_power(alpha+5, 2) +
                  0.001*(alpha+5))
    except Exception as e:
        print(f"error {e} : {alpha}")
        a = input()
        return 0


def dragCf(alpha: float):
    try:
        return \
            float(-1.4e-6 * np.float_power(alpha, 3) +
                  0.00018 * np.float_power(alpha, 2) +
                  0.0075)
    except Exception as e:
        print(f"error {e} : {alpha}")
        a = input()
        return 0


def sustCf(alpha: float):
    try:
        return \
            float(-1.e-6 * np.float_power(alpha+5, 3) +
                  0.00012 * np.float_power(alpha+5, 2) +
                  0.0025*(alpha+5))
    except Exception as e:
        print(f"error {e} : {alpha}")
        a = input()
        return 0


HOR = np.array([1.0, 0.0, 0.0])
VER = np.array([0.0, 1.0, 0.0])
ZDIR = np.array([0.0, 0.0, 1.0])


def acelM(m: float, g: float,
          Ik: float, la: float,
          sj: float, rho: float, alpha: float,
          vwind: np.ndarray, vcm: np.ndarray):
    alphax = alpha*np.pi/180
    vr = vcm-vwind
    v_ver = vr[1]*VER  # Vertical componet
    norm_v_ver = np.fabs(vr[1])

    if norm_v_ver == 0.0:
        norm_v_ver = 1.0

    v_hor = vr-v_ver  # Horizontal componet
    norm_v_hor = np.sqrt(v_hor[0]**2 + v_hor[2]**2)

    if norm_v_hor == 0.0:
        norm_v_hor = 1.0

    afg = -g*VER
    fa = dragCm(alpha)*rho*sj*np.sin(alphax)*norm_v_hor*v_hor*0.5
    fs = sustCm(alpha)*rho*sj*np.cos(alphax)*norm_v_ver*v_ver*0.5
    acm = afg - (fa + fs)/m
    lavec = -la*(np.cos(alphax)*HOR+VER*np.sin(alphax))
    dirp = ZDIR
    anAc = np.dot(np.cross(lavec, fa+fs), dirp)/Ik * 180/np.pi
    return np.concatenate((acm, np.array([anAc])))


def acelF(m: float, g: float,
          Ik: float, la: float,
          sj: float, rho: float, alpha: float,
          vwind: np.ndarray, vcm: np.ndarray):
    alphax = alpha*np.pi/180
    vr = vcm-vwind
    v_ver = vr[1]*VER  # Vertical componet
    norm_v_ver = np.fabs(vr[1])

    if norm_v_ver == 0.0:
        norm_v_ver = 1.0

    v_hor = vr-v_ver  # Horizontal componet
    norm_v_hor = np.sqrt(v_hor[0]**2 + v_hor[2]**2)

    if norm_v_hor == 0.0:
        norm_v_hor = 1.0

    afg = -g*VER
    fa = dragCf(alpha)*rho*sj*np.sin(alphax)*norm_v_hor*v_hor*0.5
    fs = sustCf(alpha)*rho*sj*np.cos(alphax)*norm_v_ver*v_ver*0.5
    acm = afg - (fa + fs)/m
    lavec = -la*(np.cos(alphax)*HOR+VER*np.sin(alphax))
    dirp = ZDIR
    anAc = np.dot(np.cross(lavec, fa+fs), dirp)/Ik * 180/np.pi
    return np.concatenate((acm, np.array([anAc])))


def integrador_rk4(f, t0, y0, yp0, dt, pasos):
    """
    Integra una ecuación diferencial de segundo orden usando RK4

    Parámetros:
    f - Función de la segunda derivada: f(t, y, yp) -> ypp
    t0 - Tiempo inicial
    y0 - Vector posición inicial
    yp0 - Vector velocidad inicial
    dt - Paso temporal
    pasos - Número de pasos a realizar

    Retorna:
    t - Array de tiempos
    y - Array de posiciones en cada tiempo
    yp - Array de velocidades en cada tiempo
    """
    # Convertimos a sistema de primer orden
    n = len(y0)
    estado = np.concatenate([y0, yp0])
    t = np.zeros(pasos + 1)
    t[0] = t0
    sol = np.zeros((pasos + 1, 2*n))
    sol[0] = estado

    def derivadas(t, estado):
        y = estado[:n]
        yp = estado[n:]
        ypp = f(t, y, yp)
        return np.concatenate([yp, ypp])

    for i in range(pasos):
        k1 = derivadas(t[i], sol[i])
        k2 = derivadas(t[i] + dt/2, sol[i] + dt*k1/2)
        k3 = derivadas(t[i] + dt/2, sol[i] + dt*k2/2)
        k4 = derivadas(t[i] + dt, sol[i] + dt*k3)
        sol[i+1] = sol[i] + (dt/6)*(k1 + 2*k2 + 2*k3 + k4)
        t[i+1] = t[i] + dt

    y = sol[:, :n]
    yp = sol[:, n:]
    return t, y, yp


class Model:
    def __init__(self, m: float, g: float,
                 Ik: float, la: float,
                 sj: float, rho: float, vwind: np.ndarray,
                 x0: np.ndarray, v0: np.ndarray, alpha: float, omega: float) -> None:
        self.m = m
        self.g = g
        self.Ik = Ik
        self.la = la
        self.sj = sj
        self.rho = rho
        self.vwind = vwind
        self.x0 = x0
        self.v0 = v0
        self.alpha = alpha
        self.omega = omega

    def _fm(self, t: float, x: np.ndarray, v: np.ndarray):
        return acelM(self.m, self.g, self.Ik, self.la, self.sj,
                     self.rho, x[-1], self.vwind, v[:-1])

    def _ff(self, t: float, x: np.ndarray, v: np.ndarray):
        return acelF(self.m, self.g, self.Ik, self.la, self.sj,
                     self.rho, x[-1], self.vwind, v[:-1])

    def integrate(self, dt: float, n: int, opt: str = "m"):
        x0 = np.concatenate((self.x0, np.array([self.alpha])))
        v0 = np.concatenate((self.v0, np.array([self.omega])))
        if opt == "m":
            return integrador_rk4(self._fm, 0, x0, v0, dt, n)
        return integrador_rk4(self._ff, 0, x0, v0, dt, n)

    def horilaunch(self, dt: float, n: int, opt: str = "m"):
        t, y, yp = self.integrate(dt, n, opt)
        yy = y[:, 1]
        xx = y[:, 0]
        yyp = CubicSpline(t, yy, bc_type='natural')
        xxp = CubicSpline(t, xx, bc_type='natural')
        roots = yyp.solve(0.0)
        tim = np.min(roots)
        return xxp(tim)


def calcular_alcance_maximo(h, vx0, vy0, g):
    """
    Calcula el alcance horizontal máximo de un proyectil.

    Parámetros:
        h (float): Altura inicial de lanzamiento (metros)
        vx0 (float): Velocidad horizontal inicial (m/s)
        vy0 (float): Velocidad vertical inicial (m/s)
        g (float): Aceleración gravitatoria (m/s²)

    Retorna:
        float: Alcance horizontal máximo (metros)
    """
    tiempo_vuelo = (vy0 + np.sqrt(vy0**2 + 2 * g * h)) / g
    return vx0 * tiempo_vuelo

# Data

# ilabel = 'ITEM'


xlabel = "CG_JAVX"
# Y <--> Z are exchanges
zlabel = "CG_JAVY"
ylabel = "CG_JAVZ"

fxlabel = "JAV_FX"
# Y <--> Z are exchanges
fzlabel = "JAV_FY"
fylabel = "JAV_FZ"

dt = 1.0/300.0  # 300 Hz capture

gweight = 0.8140  # Javeline weight N86 Best et al. - 1995 - Optimal Javelin Release

GG = 9.81267  # Braunschweig gravity

la = 0.2  # Is funtion of atrack angle and relative speed but not found the fit

Ik = 0.428  # Best et al. - 1995 - Optimal Javelin Release

Sk = 0.04725  # stimate 25 mm max diameter * 2.7 /2

rho = 1.18  # 25 Celsius and standard pressure


def obtener_nombre_base(ruta: str) -> str:
    return Path(ruta).stem


inputfile = sys.argv[1]
outputfile = sys.argv[2]


def omitvalue(x):
    return np.isnan(x) or x == 0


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
    # ii = df[ilabel].values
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
    # df = None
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
    omega = np.gradient(atracAngle, dt)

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
        alpha = np.log(a_max/np.abs(a0))/(Tp-Ts)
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
        alpha = np.log(a_max/np.abs(a0))/(Tp-Ts)
    except Exception as e:
        print(f" Fit error {e}")
        raise Exception("Bad Data")

    # Acceleration PATH
    xp = CubicSpline(ii, xcm, bc_type='natural')
    D_X = np.abs(xp(T2) - xp(T1))

    # Launch elevation
    yp = CubicSpline(ii, ycm, bc_type='natural')
    D_Y = np.abs(yp(T2) )#- yp(T1))

    zp = CubicSpline(ii, zcm, bc_type='natural')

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

    # Start Velocity
    V0_X = np.abs(vxp(T1))
    V0_Y = vyp(T1)
    V0_Z = vzp(T1)
    # Release Velocity
    V_X = np.abs(vxp(T2))
    V_Y = vyp(T2)
    V_Z = vzp(T2)
    # Release angle
    RV_A = np.arcsin(V_Y/np.sqrt(V_X**2+V_Y**2+V_Z**2))*180.0/np.pi
    # Release atract angle
    atracAnglep = CubicSpline(ii, atracAngle, bc_type='natural')
    RA_A = atracAnglep(T2)
    omegap = CubicSpline(ii, omega, bc_type='natural')
    omega_A = omegap(T2)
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
            ffl.write("LABEL,TS,TP,DT,A0,ALPHA,N,AMAX," +
                      "DX,Y,V0X,V0Y,V0Z,VX,VY,VZ,RVA,RAA,DUK,DUH," +
                      "UL,PME,PMA,RP,RH\n")
        # Write computes
        RP = calcular_alcance_maximo(yp(T2), V_X, V_Y, GG)
        flymodel = Model(gweight, GG, Ik, la, Sk, rho, np.array([0, 0, 0]),
                         np.array([xp(T2), yp(T2), zp(T2)]),
                         np.array([V_X, V_Y, V_Z]), RA_A, omega_A)  # type: ignore
        nn =int(1.4*RP/np.sqrt(V_X**2+V_Z**2)/dt)

        FLY_A = flymodel.horilaunch(dt, nn)

        ffl.write(f"{obtener_nombre_base(inputfile)},{Ts-T1},{Tp-T1},{D_T},{a0},{alpha},{n},{a_max}," +
                  f"{D_X},{D_Y},{V0_X},{V0_Y},{V0_Z}," +
                  f"{V_X},{V_Y},{V_Z},{RV_A},{RA_A},{DU_K},{DU_H}," +
                  f"{U_L},{P_ME},{P_MA},{RP},{FLY_A}\n")


if __name__ == "__main__":
    try:
        processFromArg()
    except Exception as e:
        print(f"Error on file: {inputfile}")
        print("Error ", e)
