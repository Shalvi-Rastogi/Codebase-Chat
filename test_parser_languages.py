import os
import tempfile
import unittest

from parser import parse_file, parse_repo


class ParserLanguageTests(unittest.TestCase):
    def test_extracts_javascript_functions_methods_and_jsx_callbacks(self):
        source = """const normalize = (value) => value.trim();
function format(value) {
  return normalize(value);
}
class ItemStore {
  save(item) {
    return item;
  }
}
app.get('/items', (req, res) => {
  res.json([]);
});
"""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "routes.js")
            with open(path, "w", encoding="utf-8") as source_file:
                source_file.write(source)

            chunks = parse_file(path)

        self.assertIn("normalize", [chunk["function"] for chunk in chunks])
        self.assertIn("format", [chunk["function"] for chunk in chunks])
        save_method = next(chunk for chunk in chunks if chunk["function"] == "save")
        self.assertEqual(save_method["class"], "ItemStore")
        self.assertTrue(
            any(name.startswith("anonymous_function_") for name in [
                chunk["function"] for chunk in chunks
            ])
        )

    def test_extracts_typescript_tsx_component(self):
        source = """type Props = { label: string };
export const Button = ({ label }: Props) => <button>{label}</button>;
"""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "Button.tsx")
            with open(path, "w", encoding="utf-8") as source_file:
                source_file.write(source)

            chunks = parse_file(path)

        self.assertIn("Button", [chunk["function"] for chunk in chunks])
        self.assertIn("<button>", chunks[0]["code"])

    def test_extracts_java_class_methods(self):
        source = """public class ItemStore {
  public String save(String item) {
    return item;
  }
}
"""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ItemStore.java")
            with open(path, "w", encoding="utf-8") as source_file:
                source_file.write(source)

            chunks = parse_file(path)

        save_method = next(chunk for chunk in chunks if chunk["function"] == "save")
        self.assertEqual(save_method["class"], "ItemStore")

    def test_keeps_python_function_extraction(self):
        source = "def greet(name):\n    return name\n"
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "greetings.py")
            with open(path, "w", encoding="utf-8") as source_file:
                source_file.write(source)

            chunks = parse_file(path)

        self.assertEqual(chunks[0]["function"], "greet")

    def test_parse_repo_indexes_javascript_and_skips_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            app_path = os.path.join(folder, "app.js")
            os.makedirs(os.path.join(folder, "node_modules", "vendor"))
            vendor_path = os.path.join(
                folder, "node_modules", "vendor", "index.js"
            )
            with open(app_path, "w", encoding="utf-8") as source_file:
                source_file.write("function loadItems() { return []; }\n")
            with open(vendor_path, "w", encoding="utf-8") as source_file:
                source_file.write("function vendorFunction() { return true; }\n")

            chunks = parse_repo(folder)

        names = [chunk["function"] for chunk in chunks]
        self.assertIn("loadItems", names)
        self.assertNotIn("vendorFunction", names)


if __name__ == "__main__":
    unittest.main()
