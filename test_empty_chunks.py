import sys
import types
import unittest
from unittest.mock import Mock, patch

sentence_transformers_stub = types.ModuleType("sentence_transformers")
sentence_transformers_stub.SentenceTransformer = Mock(return_value=Mock())
original_sentence_transformers = sys.modules.get("sentence_transformers")
sys.modules["sentence_transformers"] = sentence_transformers_stub
try:
    import embedder
finally:
    if original_sentence_transformers is None:
        del sys.modules["sentence_transformers"]
    else:
        sys.modules["sentence_transformers"] = original_sentence_transformers


class EmptyChunkTests(unittest.TestCase):
    def test_index_chunks_rejects_empty_input_before_qdrant(self):
        with patch.object(embedder, "setup_collection") as setup_collection:
            with self.assertRaisesRegex(ValueError, "No indexable.*functions"):
                embedder.index_chunks([])

        setup_collection.assert_not_called()

    def test_embed_and_store_rejects_empty_input_before_upsert(self):
        with patch.object(embedder.client, "upsert") as upsert:
            with self.assertRaisesRegex(ValueError, "No indexable.*functions"):
                embedder.embed_and_store([])

        upsert.assert_not_called()


if __name__ == "__main__":
    unittest.main()
