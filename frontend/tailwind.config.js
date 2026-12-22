/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        gold: {
          DEFAULT: '#D4AF37',
          light: '#F5D061',
          dark: '#9E8224',
          subtle: 'rgba(212, 175, 55, 0.1)',
        },
        navy: {
          DEFAULT: '#0B132B',
          light: '#1C2541',
          dark: '#050914',
        },
        dark: {
          DEFAULT: '#000000',
          soft: '#080a12',
          card: '#0c0f1a',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Outfit', 'system-ui', 'sans-serif'],
      },
      animation: {
        'glow': 'glow 8s ease-in-out infinite alternate',
        'shimmer': 'shimmer 2s linear infinite',
      },
      keyframes: {
        glow: {
          '0%': { opacity: '0.2' },
          '100%': { opacity: '0.5' },
        },
        shimmer: {
          from: { backgroundPosition: '200% 0' },
          to: { backgroundPosition: '-200% 0' },
        }
      }
    },
  },
  plugins: [],
}
