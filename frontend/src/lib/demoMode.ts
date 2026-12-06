/**
 * Explicitly enable evaluator personas in demo deployments.
 * Development remains demo-friendly unless explicitly disabled, but production
 * builds default to real authentication.
 */
export const demoModeEnabled =
  import.meta.env.VITE_DEMO_MODE === 'true' ||
  (import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE !== 'false')
