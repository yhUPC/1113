import math
from typing import Union, Iterable

# ---- 单位转换工具 ----
def dbm_to_watt(p_dbm: float) -> float:
    """dBm -> W"""
    return 10 ** ((p_dbm - 30) / 10)

def watt_to_dbm(p_w: float) -> float:
    """W -> dBm"""
    return 10 * math.log10(p_w) + 30

def db_to_linear(d: float) -> float:
    return 10 ** (d / 10)

def linear_to_db(x: float) -> float:
    return 10 * math.log10(x)

# ---- 通信物理量计算 ----
def fspl_reference_gain(freq_hz: float, d0: float = 1.0) -> float:
    """
    计算在参考距离 d0 下的线性参考增益（用于后续以 PL(d) 的线性形式计算接收功率）
    等价于 (lambda / (4*pi*d0))^2
    """
    c = 3e8
    lam = c / freq_hz
    return (lam / (4 * math.pi * d0)) ** 2

def path_loss_linear(d: float, freq_hz: float, n: float = 2.0, d0: float = 1.0) -> float:
    """
    返回到距离 d 的线性路径损耗因子 PL(d)，使得 P_r = P_t * PL(d)
    使用 PL(d) = PL(d0) * (d/d0)^(-n)
    """
    PL_d0 = fspl_reference_gain(freq_hz, d0)
    return PL_d0 * (d / d0) ** (-n)

def noise_power_watts(n0_dbm_per_hz: float = -174.0, bandwidth_hz: float = 3e6, noise_figure_db: float = 0.0) -> float:
    """
    计算总噪声功率（瓦特）。n0_dbm_per_hz 通常取 -174 dBm/Hz
    noise_figure_db 表示接收机噪声系数（dB）
    """
    n0_w_per_hz = dbm_to_watt(n0_dbm_per_hz)  # W/Hz
    nf_linear = db_to_linear(noise_figure_db)
    return n0_w_per_hz * bandwidth_hz * nf_linear

def received_power_watts(pt: float, pt_is_dbm: bool, d: float, freq_hz: float, n: float = 2.0, d0: float = 1.0, system_loss_db: float = 0.0) -> float:
    """
    计算接收功率（瓦特）
    - pt: 发射功率（如果 pt_is_dbm=True 则视为 dBm，否则视为瓦特）
    - system_loss_db: 额外系统损耗（天线方向性/馈线损耗等，以 dB 给出）
    """
    if pt_is_dbm:
        pt_w = dbm_to_watt(pt)
    else:
        pt_w = pt

    PL = path_loss_linear(d, freq_hz, n, d0)  # 线性比例因子
    loss_linear = db_to_linear(-system_loss_db)  # system_loss_db 为正表示损耗（dB），这里转换为乘数
    pr_w = pt_w * PL * loss_linear
    return pr_w

def snr_linear(pr_w: float, noise_w: float) -> float:
    return pr_w / noise_w

def shannon_capacity_bps(bandwidth_hz: float, snr_linear_val: float) -> float:
    """香农容量：C = B * log2(1 + SNR)"""
    return bandwidth_hz * math.log2(1 + snr_linear_val)

# ---- 便捷接口函数 ----
def compute_link(pt: float,
                 pt_is_dbm: bool,
                 freq_hz: float,
                 bandwidth_hz: float,
                 distance_m: float,
                 n: float = 2.0,
                 d0: float = 1.0,
                 n0_dbm_per_hz: float = -174.0,
                 noise_figure_db: float = 0.0,
                 system_loss_db: float = 0.0):
    """
    计算并返回：接收功率(W), 接收功率(dBm), 噪声功率(W), SNR(linear), SNR(dB), 香农容量(bps)
    """
    pr_w = received_power_watts(pt, pt_is_dbm, distance_m, freq_hz, n, d0, system_loss_db)
    pr_dbm = watt_to_dbm(pr_w) if pr_w > 0 else float('-inf')
    noise_w = noise_power_watts(n0_dbm_per_hz, bandwidth_hz, noise_figure_db)
    snr_l = snr_linear(pr_w, noise_w)
    snr_db = linear_to_db(snr_l) if snr_l > 0 else float('-inf')
    capacity_bps = shannon_capacity_bps(bandwidth_hz, snr_l)
    return {
        "Pr_W": pr_w,
        "Pr_dBm": pr_dbm,
        "Noise_W": noise_w,
        "SNR_linear": snr_l,
        "SNR_dB": snr_db,
        "Capacity_bps": capacity_bps
    }

# ---- 示例使用 ----
if __name__ == "__main__":
    # 推荐的示例参数（和我之前给你的例子一致）
    Pt_dbm = 20.0            # 20 dBm = 0.1 W
    bandwidth = 1e6          # 3 MHz
    freq = 2.4e9             # 2.4 GHz
    distances = [50, 100, 200, 500]  # 要计算的多个距离，单位：m
    n = 2.0                  # 路径损耗指数
    noise_figure_db = 0.0    # 如果想考虑接收机噪声系数可以改成 e.g. 5 dB
    system_loss_db = 0.0     # 系统其它损耗，e.g. 2 dB

    print("参数: Pt = {} dBm, B = {} Hz, f = {} Hz, n = {}, NF = {} dB\n".format(Pt_dbm, bandwidth, freq, n, noise_figure_db))
    for d in distances:
        res = compute_link(Pt_dbm, True, freq, bandwidth, d, n, 1.0, -174.0, noise_figure_db, system_loss_db)
        print(f"距离 {d} m:")
        print(f"  接收功率: {res['Pr_W']:.3e} W  = {res['Pr_dBm']:.2f} dBm")
        print(f"  噪声功率: {res['Noise_W']:.3e} W")
        print(f"  SNR: {res['SNR_linear']:.3e} = {res['SNR_dB']:.2f} dB")
        print(f"  香农容量: {res['Capacity_bps'] / 1e6:.2f} Mbps\n")
