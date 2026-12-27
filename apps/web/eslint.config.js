import js from '@eslint/js'
import hooks from 'eslint-plugin-react-hooks'
import globals from 'globals'
import ts from 'typescript-eslint'

export default ts.config(
  { ignores: ['dist', 'dist-demo', 'designs', 'src/api/generated', 'test-results', 'playwright-report'] },
  js.configs.recommended,
  ts.configs.strict,
  hooks.configs.flat.recommended,
  { languageOptions: { globals: globals.browser } },
  { files: ['demo/*.mjs'], languageOptions: { globals: globals.node } },
)
