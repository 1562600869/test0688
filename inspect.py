#!/usr/bin/env python3

import sys
import json
import os
from datetime import datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspect_data.json")
VALID_ENVS = ("prod", "staging", "dev", "test")
VALID_METRICS = ("cpu", "mem", "disk")


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"servers": {}}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse_args(argv):
    args = []
    kwargs = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            key = argv[i][2:]
            if i + 1 < len(argv):
                kwargs[key] = argv[i + 1]
                i += 2
            else:
                kwargs[key] = ""
                i += 1
        else:
            args.append(argv[i])
            i += 1
    return args, kwargs


def cmd_add_server(args, kwargs):
    if len(args) < 1:
        print("错误: 缺少服务器名称")
        print("用法: inspect.py add-server <名称> --ip <IP> --role <角色> --env <环境>")
        sys.exit(1)

    name = args[0]
    ip = kwargs.get("ip", "")
    role = kwargs.get("role", "")
    env = kwargs.get("env", "")

    if not ip:
        print("错误: 缺少 --ip 参数")
        sys.exit(1)
    if not env:
        print("错误: 缺少 --env 参数")
        sys.exit(1)
    if env not in VALID_ENVS:
        print(f"错误: 环境 '{env}' 不合法，只能是: {', '.join(VALID_ENVS)}")
        sys.exit(1)

    data = load_data()
    if name in data["servers"]:
        print(f"错误: 服务器 '{name}' 已存在")
        sys.exit(1)

    data["servers"][name] = {
        "ip": ip,
        "role": role,
        "env": env,
        "records": [],
    }
    save_data(data)
    print(f"已添加服务器: {name} ({ip}) [{env}]")


def cmd_record(args, kwargs):
    if len(args) < 1:
        print("错误: 缺少服务器名称")
        print("用法: inspect.py record <名称> --cpu <值> --mem <值> --disk <值> --status <状态> --notes <备注>")
        sys.exit(1)

    name = args[0]
    data = load_data()

    if name not in data["servers"]:
        print(f"错误: 服务器 '{name}' 不存在")
        sys.exit(1)

    try:
        cpu = int(kwargs.get("cpu", "0"))
        mem = int(kwargs.get("mem", "0"))
        disk = int(kwargs.get("disk", "0"))
    except ValueError:
        print("错误: --cpu, --mem, --disk 必须是整数")
        sys.exit(1)

    for name_, val in (("CPU", cpu), ("内存", mem), ("磁盘", disk)):
        if val < 0 or val > 100:
            print(f"错误: {name_} 值 {val} 不合法，必须在 0-100 之间")
            sys.exit(1)

    status = kwargs.get("status", "normal")
    notes = kwargs.get("notes", "")

    record = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cpu": cpu,
        "mem": mem,
        "disk": disk,
        "status": status,
        "notes": notes,
    }

    data["servers"][name]["records"].append(record)
    save_data(data)
    print(f"已记录 {name} 巡检数据: CPU={cpu}% 内存={mem}% 磁盘={disk}% 状态={status}")


def cmd_list_servers(args, kwargs):
    data = load_data()
    servers = data["servers"]

    if not servers:
        print("暂无服务器记录")
        return

    header = f"{'名称':<16}{'IP地址':<18}{'环境':<10}{'角色':<14}{'最近巡检':<22}"
    print(header)
    print("-" * len(header))

    for name, info in servers.items():
        records = info["records"]
        last_time = records[-1]["time"] if records else "未巡检"
        print(f"{name:<16}{info['ip']:<18}{info['env']:<10}{info['role']:<14}{last_time:<22}")


def cmd_alerts(args, kwargs):
    data = load_data()
    servers = data["servers"]
    alerts = []

    for name, info in servers.items():
        records = info["records"]
        if not records:
            continue
        latest = records[-1]
        reasons = []
        if latest["cpu"] > 80:
            reasons.append(f"CPU={latest['cpu']}%")
        if latest["mem"] > 90:
            reasons.append(f"内存={latest['mem']}%")
        if latest["disk"] > 85:
            reasons.append(f"磁盘={latest['disk']}%")
        if reasons:
            alerts.append((name, info["ip"], latest, reasons))

    if not alerts:
        print("最近一次巡检中无告警")
        return

    print(f"{'名称':<16}{'IP地址':<18}{'告警原因':<30}{'巡检时间':<22}")
    print("-" * 86)
    for name, ip, latest, reasons in alerts:
        reason_str = ", ".join(reasons)
        print(f"{name:<16}{ip:<18}{reason_str:<30}{latest['time']:<22}")


def cmd_trend(args, kwargs):
    if len(args) < 1:
        print("错误: 缺少服务器名称")
        print("用法: inspect.py trend <名称> --metric <cpu|mem|disk>")
        sys.exit(1)

    name = args[0]
    metric = kwargs.get("metric", "")

    if not metric:
        print("错误: 缺少 --metric 参数")
        sys.exit(1)
    if metric not in VALID_METRICS:
        print(f"错误: 指标 '{metric}' 不合法，只能是: {', '.join(VALID_METRICS)}")
        sys.exit(1)

    data = load_data()
    if name not in data["servers"]:
        print(f"错误: 服务器 '{name}' 不存在")
        sys.exit(1)

    records = data["servers"][name]["records"]
    if not records:
        print(f"服务器 '{name}' 暂无巡检记录")
        return

    last_10 = records[-10:]
    print(f"服务器 '{name}' 最近{len(last_10)}次 {metric} 趋势:")
    print(f"{'巡检时间':<22}{'数值':>8}")
    print("-" * 30)
    for r in last_10:
        print(f"{r['time']:<22}{r[metric]:>6}%")


def main():
    if len(sys.argv) < 2:
        print("服务器巡检管理工具")
        print()
        print("用法:")
        print("  inspect.py add-server <名称> --ip <IP> --role <角色> --env <环境>")
        print("  inspect.py record <名称> --cpu <值> --mem <值> --disk <值> --status <状态> --notes <备注>")
        print("  inspect.py list-servers")
        print("  inspect.py alerts")
        print("  inspect.py trend <名称> --metric <cpu|mem|disk>")
        print()
        print(f"环境可选值: {', '.join(VALID_ENVS)}")
        print(f"指标可选值: {', '.join(VALID_METRICS)}")
        sys.exit(0)

    command = sys.argv[1]
    args, kwargs = parse_args(sys.argv[2:])

    commands = {
        "add-server": cmd_add_server,
        "record": cmd_record,
        "list-servers": cmd_list_servers,
        "alerts": cmd_alerts,
        "trend": cmd_trend,
    }

    if command not in commands:
        print(f"错误: 未知命令 '{command}'")
        print(f"可用命令: {', '.join(commands.keys())}")
        sys.exit(1)

    commands[command](args, kwargs)


if __name__ == "__main__":
    main()
