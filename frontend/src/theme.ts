import { createTheme } from '@mui/material/styles';

/** App theme: the blue brand colour from the original map page, with a light grey page background. */
export const theme = createTheme({
  palette: {
    primary: { main: '#1565c0', dark: '#0d47a1' },
    background: { default: '#f3f5f9', paper: '#ffffff' },
    text: { primary: '#1d2433', secondary: '#6b7385' },
  },
  shape: { borderRadius: 8 },
  typography: {
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
    fontSize: 14,
  },
});
