# Word DOCX PR Diff

Readable diffs of Word (`.docx`) files in your pull requests — **no local setup, no Git config**.

When a PR changes a `.docx` file, this action converts the old and new versions to Markdown and posts the difference as a PR comment (and in the job summary). Tables are compared row by row.

```diff
 本書はシステムの設計を定める。

-応答時間は3秒以内とする。
+応答時間は1秒以内とする。

 | 項目 | 値 |
 | --- | --- |
-| CPU | 4コア |
+| CPU | 8コア |
+| メモリ | 16GB |
```

## Usage

Add `.github/workflows/docx-diff.yml` to your repository:

```yaml
name: docx diff
on: pull_request

permissions:
  contents: read
  pull-requests: write

jobs:
  diff:
    runs-on: ubuntu-latest
    steps:
      - uses: NaoE241/docx-diff-action@v1
```

That's all. The comment is updated in place on every push, so the PR doesn't fill up with comments.

## Inputs

| Name | Default | Description |
| --- | --- | --- |
| `github-token` | `${{ github.token }}` | Token used to read files and post the comment |
| `pattern` | `**/*.docx` | Glob pattern(s) of files to diff, comma separated |
| `context-lines` | `3` | Unchanged lines shown around each change |
| `comment` | `true` | Set to `false` to write only the job summary |

## Privacy

Everything runs inside your own GitHub Actions runner. Your documents are never sent to any outside server.

## Notes

- PRs from forks get a read-only token, so the diff is shown in the job summary instead of a comment.
- Formatting-only changes (font, color, spacing) are not shown yet; text, headings, lists and tables are.

## 日本語

PRで変更されたWordファイル（.docx）の差分を、PRコメントとして読みやすく表示するGitHub Actionです。上の設定ファイルを1つ置くだけで使え、各自のPCでの設定は不要です。文書はGitHub Actionsの実行環境内だけで処理され、外部には送信されません。

## License

MIT
