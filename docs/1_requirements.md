> **Purpose:** Define the product vision, problem statement, users, requirements, scope, and success criteria. This document is the single source of truth for what is being built.

# 1_requirements

# MVP for CampusCloud Pro

## Philosophy : Ease of use
## Problem it solves : Deploy, scale, and manage applications without the AWS complexity.

---
A full-stack cloud platform built for simplicity.

# services
## compute
1. static site hosting (with custom domain and ssl)
2. app service for dynamic sites and apis (with custom domain and ssl + environment variables + logging)
## storage
2. postgres db
1. blob storage (s3)

## Architecture
- 3 parts:
    1. coolify running on the VM (the actual resource hosting)
    2. the fastapi + postgres server (user facing apis and control plane)
    3. the react frontend (user facing ui)