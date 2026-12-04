# vps库存监控

每 10 分钟检查一次, 有变化才推微信, 没变化不打扰。

## 监控目标

| 目标 | 现价 | 提醒条件 |
| --- | --- | --- |
| CloudCone BF-26-SSD-VPS-1 | $13.89/年 | 标价消失(涨价/下架/售罄)或重新有货 |
| RackNerd 1GB KVM VPS | $21.99/年 | 降到 $15.98 及以下, 或任何降价 |

VPSFree 免费档不在脚本里, 自己去官网看。

## 安装步骤(只做一次)

### 1. 传文件到仓库

- `monitor.py`、`targets.json`、`README.md` 这三个文件: 在仓库页点 Add file → Upload files, 直接拖进来。
- `.github/workflows/monitor.yml`: 在仓库页点 Add file → Create new file, 文件名一栏填 `.github/workflows/monitor.yml`, 内容复制下面这段, 点 Commit new file:

```yaml
name: VPS stock monitor

on:
  schedule:
    - cron: "*/10 * * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run monitor
        env:
          PUSHPLUS_TOKEN: ${{ secrets.PUSHPLUS_TOKEN }}
        run: python monitor.py
      - name: Save state
        run: |
          git config user.name "vps-monitor"
          git config user.email "vps-monitor@users.noreply.github.com"
          git add state.json
          git diff --cached --quiet || git commit -m "update state [skip ci]"
          git push
```

### 2. 加 PushPlus 密钥

1. 打开 https://www.pushplus.plus/ , 微信扫码登录。
2. 点“一对一推送”, 复制你的 token。
3. 回到仓库 → Settings → Secrets and variables → Actions → New repository secret。
4. Name 填 `PUSHPLUS_TOKEN`, Secret 填复制的 token, 点 Add secret。

### 3. 手动跑一次验证

仓库页 → Actions → 左边点 VPS stock monitor → Run workflow → Run workflow。
等一两分钟, 点进去看日志: 两行 `[cloudcone]`、`[racknerd]` 都是 `status ok` 就说明通了。
跑完后仓库里会多一个 `state.json`, 这是正常的, 以后每次运行都会自动更新它。

## 提醒规则

- 只有状态**变化**才推送: CloudCone 有货变没货(或反过来)、RackNerd 降价。
- 页面打不开、结构变了、首次运行: 只记日志, 不推送, 不会误报。
- 想改目标或价格: 改 `targets.json` 里的数字和链接就行, 不用动脚本。

## 本地测试

```bash
python3 monitor.py
```

不设 `PUSHPLUS_TOKEN` 时只打印不推送。跑两遍, 第二遍应该没有任何推送。
