import React from 'react';

/** Keeps a failed page (for example a chunk that would not download) from blanking the whole app. */
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { failed: false };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidUpdate(previous) {
    if (previous.resetKey !== this.props.resetKey && this.state.failed) this.setState({ failed: false });
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="card text-center" role="alert">
        <p>This page could not be shown.</p>
        <button className="btn mt-3" onClick={() => window.location.reload()}>Reload</button>
      </div>
    );
  }
}
