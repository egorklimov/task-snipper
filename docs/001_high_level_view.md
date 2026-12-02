# 001 Workspace model

Tasksnipper helps users track work across projects.

## Core entities and relationships

```mermaid
flowchart TD
    Organization -->|has members| User
    Organization -->|contains| Project
    Project -->|contains| Issue
    User -->|creates and manages| Project
    User -->|views and edits, subject to access policies| Issue
```

## Entities

### Organization

An organization is a tenant in the system. Its data is isolated from that of other organizations. Each organization has an ID, a title, and its own users. Administrators can change organization settings and manage users.

API:
* Create organization
* Get all organizations
* Get organization by id
* Edit Organization
* Delete organization (for now deletes all other entities connected with organization)

### User

A user is a person or service account associated with an organization. A user has a name, email address, avatar, and role-based access control (RBAC) rules that define their permissions.

API:
* Whoami - get information about the current user
* Create - regular user or service account
* Find - find user by email

### Project

A project is a collection of users and issues within an organization.

It has:

* A title
* An internal ID
* A description

API:
* CRUD

### Issue

An issue is a record describing a task that needs to be done.

It has:

* A short, memorable ID
* A link to its project
* A title
* A description
* Tags [nice to have]
* Links to other issues
* Creation and last-updated timestamps
* A status, predefined at first and configurable by users later
* File attachments (raw files) [nice to have]
* Access policies: **readers** can view it, and **editors** can change it. People without access cannot view or find it.
* Comments [nice to have]

Users should be able to:

* Find an issue by title [nice to have: search by description or semantic search]
* Open and view it in the UI
* Receive live updates without refreshing the page
* Receive notifications when it changes
* Delete and edit it
* Comment on it
* Upload attachments

Invariants:

* **Duplicate issues:** Within a project, a known creator cannot create multiple issues with the same title and description.
* **Tenant isolation:** One organization cannot see another organization's projects or issues.

API [REST]:
* CRUD
* Link one issue to another with the comment describing link type (link types stored per project)
* Change only the status
* Add Comments (also CRUD for comments)

API [Async]:
* Websocket or SSE API for live updates

## General API considerations

REST creation requests return the saved resource after the write completes.
