# Dawrak - System diagrams
> Simplified editable versions. The final diagrams are the images in `images/`.


## 1. Context diagram

```mermaid
flowchart LR
  C[Customer]
  O[Business owner]
  A[Admin]
  S((Dawrak system))
  C -- "Search, book" --> S
  S -- "Ticket, alerts" --> C
  O -- "Manage queue" --> S
  S -- "Stats, bookings" --> O
  A -- "Approve, suspend" --> S
  S -- "Platform stats" --> A
```

## 2. Data flow diagram (level 1)

```mermaid
flowchart LR
  C1[Customer] <-->|credentials| P1(1.0 Account and login) <-->|user records| D1[(D1 Users)]
  C2[Customer] <-->|book, cancel| P2(2.0 Search and book) <-->|ticket data| D3[(D3 Bookings)]
  O[Owner] <-->|call, complete| P3(3.0 Queue manager) <-->|business data| D2[(D2 Businesses)]
  A[Admin] <-->|approve, ban| P4(4.0 Platform admin) <-->|set status| D2b[(D2 Businesses)]
```

## 3. Use case diagram

```mermaid
flowchart LR
  Cu([Customer])
  Ow([Business owner])
  Ad([Admin])
  subgraph sys["Dawrak system"]
    direction TB
    U1("Register / log in")
    U2("Search businesses")
    U3("Book queue ticket")
    U4("Book appointment")
    U5("Track queue status")
    U6("Cancel booking")
    U7("Review a business")
    O1("Run the queue")
    O2("Manage services")
    O3("Manage staff")
    O4("Set hours and info")
    O5("View statistics")
    A1("Approve businesses")
    A2("Manage users")
    A3("Monitor bookings")
    A4("Handle reports")
  end
  Cu --- U1 & U2 & U3 & U4 & U5 & U6 & U7
  Ow --- O1 & O2 & O3 & O4 & O5
  Ad --- A1 & A2 & A3 & A4
```

## 4. Class diagram - core

```mermaid
classDiagram
  class User {
    +int id
    +string username
    +string phone
    +bool is_suspended
    +has_role(role) bool
    +primary_role() string
  }
  class Category {
    +int id
    +string name
    +string icon
    +bool is_active
  }
  class Business {
    +int id
    +string name
    +string city
    +time opening_time
    +time closing_time
    +int travel_buffer_min
    +string status
  }
  class BusinessStaff {
    +int id
    +string name
    +string job_title
    +bool is_active
  }
  class Service {
    +int id
    +string name
    +int duration_min
    +decimal price
    +bool is_active
  }
  class Report {
    +int id
    +string message
    +bool is_resolved
  }
  class AuditLog {
    +int id
    +string action
    +string object_type
    +datetime created_at
  }
  User "1" --> "0..*" Business : owns
  Category "1" --> "0..*" Business : classifies
  Business "1" *-- "0..*" BusinessStaff : employs
  Business "1" *-- "0..*" Service : offers
  User "1" --> "0..*" Report : files
  Business "0..1" <-- "0..*" Report : about
  User "1" --> "0..*" AuditLog : performs
```

## 5. Class diagram - booking and queue

```mermaid
classDiagram
  class User
  class Business
  class Service
  class Booking {
    +int id
    +string booking_type
    +datetime scheduled_for
    +string status
    +bool is_demo
  }
  class QueueSession {
    +int id
    +date date
    +int last_number
    +bool is_open
  }
  class QueueTicket {
    +int id
    +int number
    +string status
    +datetime called_at
    +datetime started_at
    +datetime finished_at
  }
  class Review {
    +int id
    +int rating
    +string comment
  }
  class Notification {
    +int id
    +string title
    +string kind
    +bool is_read
  }
  User "1" --> "0..*" Booking : makes
  Business "1" --> "0..*" Booking : receives
  Service "1" --> "0..*" Booking : booked as
  Business "1" *-- "0..*" QueueSession : runs daily
  QueueSession "1" *-- "0..*" QueueTicket : contains
  Booking "1" -- "0..1" QueueTicket : gets
  Booking "1" -- "0..1" Review : rated by
  User "1" --> "0..*" Notification : receives
```
