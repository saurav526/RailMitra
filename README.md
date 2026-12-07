<div align="center">

# RailMitra

**Production-Grade Multilingual AI Assistant & Real-Time Tracking Platform for Indian Railways**

[![CI](https://github.com/saurav526/RailMitra/actions/workflows/ci.yml/badge.svg)](https://github.com/saurav526/RailMitra/actions/workflows/ci.yml)
[![Data Validation](https://github.com/saurav526/RailMitra/actions/workflows/validate-data.yml/badge.svg)](https://github.com/saurav526/RailMitra/actions/workflows/validate-data.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React PWA](https://img.shields.io/badge/React-Vite%20PWA-61DAFB?logo=react&logoColor=black)](https://vitejs.dev/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis 7](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

RailMitra is an end-to-end engineering platform that delivers real-time train status, delay analytics, station boards, and proactive disruption alerts across **Web (PWA)**, **Telegram**, and **WhatsApp**. Built for Indian Railways commuters, it combines a deterministic, low-latency multilingual NLU engine (**English, Hindi, Hinglish, Marathi, and Marathi-Latin**) with a guarded Gemini LLM fallback, a circuit-broken live data provider chain, and stale-safe Redis caching.

## Table of Contents

1. [Core Capabilities](#core-capabilities)
2. [System Architecture](#system-architecture)
3. [Repository Structure](#repository-structure)
4. [Quick Start](#quick-start)
5. [API Reference](#api-reference)
6. [Data Pipeline & ML](#data-pipeline--ml)
7. [Testing & Quality Assurance](#testing--quality-assurance)
8. [Security, Privacy & Deployment](#security-privacy--deployment)
9. [Documentation, Roadmap & License](#documentation-roadmap--license)
