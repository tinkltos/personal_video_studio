import { Component, ErrorInfo, ReactNode } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  Alert,
  CssBaseline,
  ThemeProvider,
  createTheme,
} from '@mui/material';
import {
  Error as ErrorIcon,
  Refresh,
  Home,
} from '@mui/icons-material';

const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: {
      main: '#6200ea',
      light: '#7c4dff',
      dark: '#3700b3',
    },
    secondary: {
      main: '#00b0ff',
      light: '#40c4ff',
      dark: '#0091ea',
    },
    background: {
      default: '#121212',
      paper: '#1e1e1e',
    },
  },
  typography: {
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
  },
});

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error, errorInfo: null };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
    this.setState({ error, errorInfo });
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  handleGoHome = () => {
    window.location.href = '/dashboard';
  };

  render() {
    if (this.state.hasError) {
      return (
        <ThemeProvider theme={theme}>
          <CssBaseline />
          <Container maxWidth="xl" style={{ padding: '2rem' }}>
            <Paper sx={{ p: 4, border: '1px solid #333', mb: 3 }}>
              <Box display="flex" alignItems="center" gap={2} mb={2}>
                <ErrorIcon style={{ fontSize: 48, color: '#f44336' }} />
                <Typography variant="h4" color="error">
                  Something went wrong
                </Typography>
              </Box>
              <Alert severity="error" sx={{ mb: 2 }}>
                {this.state.error?.message || 'An unknown error occurred'}
              </Alert>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
                Please try refreshing the page or contact support if the problem persists.
              </Typography>
              <Box display="flex" gap={2}>
                <Button
                  variant="contained"
                  startIcon={<Refresh />}
                  onClick={this.handleReset}
                >
                  Try Again
                </Button>
                <Button
                  variant="outlined"
                  startIcon={<Home />}
                  onClick={this.handleGoHome}
                >
                  Go to Dashboard
                </Button>
              </Box>
            </Paper>
          </Container>
        </ThemeProvider>
      );
    }

    return this.props.children;
  }
}
