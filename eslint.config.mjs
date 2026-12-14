// ESLint configuration for the browser code in this repo:
//   - fuel/static/fuel/: the plain-JavaScript Swagger UI page (docs.js).
//   - frontend/: the React + MUI map app (TypeScript).
// Swagger UI (SwaggerUIBundle) is loaded from a CDN in the template, so it is declared as a global.
import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

export default [
  { ignores: ['fuel/static/fuel/app/**', 'frontend/dist/**'] },
  js.configs.recommended,
  {
    files: ['fuel/static/fuel/**/*.js'],
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: 'script',
      globals: {
        ...globals.browser,
        SwaggerUIBundle: 'readonly',
      },
    },
    rules: {
      'no-unused-vars': ['error', { args: 'none' }],
      eqeqeq: 'error',
      curly: ['error', 'multi-line'],
    },
  },
  ...tseslint.config({
    files: ['frontend/**/*.{ts,tsx}'],
    extends: [tseslint.configs.recommended],
    languageOptions: { globals: globals.browser },
  }),
  {
    files: ['frontend/**/*.{ts,tsx}'],
    plugins: { 'react-hooks': reactHooks },
    rules: reactHooks.configs.recommended.rules,
  },
];
