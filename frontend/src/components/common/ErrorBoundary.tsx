import { Component, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error("ErrorBoundary caught:", error, errorInfo);
  }

  render() {
    if (this.state.hasError && this.state.error) {
      if (this.props.fallback) return this.props.fallback;
      return (
        <div className="p-6 max-w-2xl mx-auto space-y-4">
          <h2 className="font-headline text-lg font-bold text-rose-700">Something went wrong</h2>
          <pre className="text-sm bg-rose-50 p-4 rounded-xl overflow-auto text-rose-900 font-mono whitespace-pre-wrap break-words">
            {this.state.error.message}
          </pre>
          <p className="text-sm text-on-surface-variant">
            Check the browser console (F12) for more details.
          </p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, error: null })}
            className="px-4 py-2 bg-primary text-white rounded-xl font-medium"
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
