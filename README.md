日本語 | [English](README.en.md)

# xangi-report

AIとの会話で作ったHTMLレポートを保存し、PC・スマホから読み返すxangi拡張です。初版の対応形式と、指定がない場合の既定はHTMLです。

<p>
  <img src="docs/images/xangi-report-cover.png" width="640" alt="xangi-reportのカバー画像。レポートのアイコン、レポート一覧、棒グラフのイラスト">
</p>

## 主な機能

- HTMLや過去のアーティファクトを取り込み、原本と更新履歴を保存。
- カードとリストを切り替え、更新日・作成日・タイトルで並べ替え。
- キーワードで検索し、カテゴリ・タグ・スターで絞り込み。
- レポートを拡大・縮小し、グラフや計算ツールを操作。
- レポートをアーカイブし、必要なときに復元。
- Notionに手動または自動で保存。

## Quickstart

Node.js 22以上とnpmが必要です。実行時依存はありません。

```sh
npm ci
npm run configure -- --id xangi-report --name xangi-report --features ui,ai
npm test
npm run build
```

[セットアップ](XANGI_SETUP.md)に従って登録・起動します。既存環境のIDや保存先を変える場合は、先にデータの移行・復元方法を確認してください。Notion保存の既定は無効です。[操作サンプル](examples/comparison.html)も使えます。

## ドキュメント

- [セットアップ・拡張登録](XANGI_SETUP.md)
- [使い方・設定・復旧・検証](docs/usage.md)
- [構成・認証・データ管理](docs/design.md)
- [HTTP API](docs/api.md)
- [生成・登録スキル](skills/xangi-report/SKILL.md) / [Notion保存スキル](skills/xangi-report-save/SKILL.md)
- [English setup](XANGI_SETUP.en.md) / [usage](docs/en/usage.md) / [design](docs/en/design.md) / [API](docs/en/api.md)

xangi-reportは[HTML共有くん](https://github.com/minorun365/html-share)に着想を得ました。作者の皆さんに感謝します。

## License

MIT
