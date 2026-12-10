#let person-list(path) = for person in json(path) [
  - #person.name is #person.age years old.
]
